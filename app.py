from flask import Flask, render_template, jsonify, request, redirect, url_for, session, flash
import speech_recognition as sr
import google.generativeai as genai
from google.api_core import exceptions as google_api_exceptions
import pyttsx3
import mediapipe as mp
import cv2
import threading
import numpy as np
import base64
import time
import csv
import os
import secrets
import re
from datetime import datetime, timedelta
import pandas as pd
from dotenv import load_dotenv
from response_history import save_response_to_csv, get_previous_responses, get_response_context, RESPONSES_CSV_FILE
from auth import authenticate_user, register_user, get_user

# Load environment variables from .env file
load_dotenv()

app = Flask(__name__)
# Set a secret key for session management
app.secret_key = secrets.token_hex(16)
# Session will last for 1 hour
app.permanent_session_lifetime = timedelta(hours=1)

# Configure Gemini API from environment variable
GEMINI_API_KEY = os.getenv('GENAI_API_KEY', 'YOUR_GEMINI_API_KEY_HERE')
genai.configure(api_key=GEMINI_API_KEY)
# Use a model that exists for v1beta generateContent.
GEMINI_MODEL = "gemini-2.5-flash"

# Verify the responses history file path at startup
print(f"Using response history file: {RESPONSES_CSV_FILE}")
if os.path.isfile(RESPONSES_CSV_FILE):
    print(f"Existing responses history file found with {sum(1 for _ in open(RESPONSES_CSV_FILE))-1} entries")
else:
    print(f"No existing responses history file found, will create at: {RESPONSES_CSV_FILE}")

mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils
hands = mp_hands.Hands(min_detection_confidence=0.7, min_tracking_confidence=0.7)

# Global variables
stop_speaking = False  # Legacy flag to pause AI speech
current_explanation = ""
speech_paused = False  # Flag to track if speech is paused
speech_queue = []  # Queue to store remaining text to speak
pause_speech = False  # Authoritative pause flag set by hand detection
speech_lock = threading.Lock()
speech_queue_event = threading.Event()
tts_idle_event = threading.Event()
last_hand_detection_time = 0  # Time of the last hand detection
HAND_DETECTION_COOLDOWN = 5  # Cooldown period in seconds
HAND_DETECTION_MIN_SECONDS = 0.8  # Require a steady raised hand
HAND_RAISE_MIN_FRAMES = 8  # Require multiple consecutive frames
SPEECH_HAND_GRACE_SECONDS = 1.2  # Ignore hand detection right after speech starts
HAND_RAISE_Y_MARGIN = 0.05  # Require a noticeable raise over the wrist
hand_raised_start_time = 0.0
hand_raised_frames = 0
speech_active = False
speech_start_time = 0.0
tts_worker_started = False
hand_lowered_frames = 0
hand_state_lock = threading.Lock()
HAND_LOWER_MIN_FRAMES = 6
DETECTION_LOG_INTERVAL_SECONDS = 1.0
last_detection_log_time = 0.0

# Authentication middleware
def login_required(f):
    def decorated_function(*args, **kwargs):
        if 'user' not in session:
            return redirect(url_for('login_page'))
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

# Function to get a fresh TTS engine instance
def get_tts_engine():
    """Creates or refreshes the text-to-speech engine"""
    try:
        engine = pyttsx3.init()
        # Set properties for clear speech
        engine.setProperty("rate", 150)  # Adjust speech speed
        engine.setProperty("volume", 1.0)  # Maximum volume
        
        # Try to use a more natural sounding voice if available
        voices = engine.getProperty('voices')
        if voices:
            for voice in voices:
                # Prefer Microsoft voices if available
                if "microsoft" in voice.id.lower():
                    engine.setProperty('voice', voice.id)
                    break
            # If no Microsoft voice found, use the first available voice
            else:
                engine.setProperty('voice', voices[0].id)
        
        return engine
    except Exception as e:
        print(f"Error creating TTS engine: {str(e)}")
        return pyttsx3.init()  # Fallback initialization


def split_sentences(text):
    """Split text into sentences while preserving period delimiters."""
    if not text:
        return []

    # Split on ., ?, ! and line breaks so full responses are queued correctly.
    sentences = re.split(r'(?<=[.!?])\s+|\n+', text)
    return [s.strip() for s in sentences if s.strip()]


def tts_worker_loop():
    """Background worker that speaks queued sentences sequentially."""
    global pause_speech, speech_paused, speech_active, speech_start_time

    engine = get_tts_engine()
    tts_idle_event.set()

    while True:
        speech_queue_event.wait()

        while True:
            if pause_speech:
                break

            with speech_lock:
                if not speech_queue:
                    break
                sentence = speech_queue.pop(0)

            if sentence.strip():
                if not speech_active:
                    print("Speech started")
                tts_idle_event.clear()
                speech_active = True
                speech_start_time = time.time()
                print(f"Speaking: '{sentence[:30]}...'")
                engine.say(sentence)
                engine.runAndWait()
                print("Finished speaking sentence")

        if pause_speech:
            print("Speech paused due to hand detection.")
            speech_paused = True
            speech_active = False
            speech_queue_event.clear()
            tts_idle_event.set()
            # Wait for resume signal
            while pause_speech:
                time.sleep(0.1)
            print("Speech resumed")
            speech_paused = False
            # Resume processing remaining queue
            if speech_queue:
                speech_queue_event.set()
            continue

        with speech_lock:
            if not speech_queue:
                if speech_active:
                    print("Speech finished")
                speech_active = False
                speech_paused = False
                speech_queue_event.clear()
                tts_idle_event.set()


def start_tts_worker():
    """Start the TTS worker thread once."""
    global tts_worker_started
    if tts_worker_started:
        return
    tts_worker_started = True
    threading.Thread(target=tts_worker_loop, daemon=True).start()


def queue_speech(sentences, replace=False):
    """Thread-safe queue update for TTS."""
    global speech_queue

    with speech_lock:
        if replace:
            speech_queue = list(sentences)
        else:
            speech_queue.extend(sentences)

    speech_queue_event.set()


def resume_speech_if_needed():
    """Resume speech if there is remaining queued text."""
    start_tts_worker()
    with speech_lock:
        has_queue = bool(speech_queue)
    if has_queue:
        speech_queue_event.set()


def speak_text(text):
    """Queues text for speech; TTS runs on a background thread."""
    global stop_speaking, pause_speech, speech_paused

    print("Starting text-to-speech for:", text[:50], "..." if len(text) > 50 else "")

    start_tts_worker()

    if not text:
        resume_speech_if_needed()
        return

    # New speech should not inherit a previous stop request
    stop_speaking = False
    pause_speech = False
    speech_paused = False

    sentences = split_sentences(text)
    print(f"Split into {len(sentences)} sentences")
    queue_speech(sentences, replace=True)


def speak_answer_and_resume(answer, original_queue):
    """Speak a follow-up answer, then resume a paused explanation."""
    global speech_queue, speech_paused, stop_speaking, pause_speech

    # Speak the answer without losing the original explanation.
    speech_queue = []
    stop_speaking = False
    pause_speech = False
    speech_paused = False
    answer_sentences = split_sentences(answer)
    resume_notice = ["Now resuming the previous explanation from where we left off."]
    combined_queue = ["Question asked.", "Here's the answer:"] + answer_sentences + resume_notice + original_queue
    queue_speech(combined_queue, replace=True)


def detect_hand(frame):
    """Detects if a hand is raised in the given frame."""
    global stop_speaking, pause_speech, last_hand_detection_time, speech_paused
    global hand_raised_start_time, hand_raised_frames, hand_lowered_frames
    global speech_active, speech_start_time, last_detection_log_time
    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    result = hands.process(frame_rgb)

    current_time = time.time()

    # Ignore early frames right after speech starts
    if speech_active and speech_start_time and current_time - speech_start_time < SPEECH_HAND_GRACE_SECONDS:
        return False

    hand_raised_now = False
    if result.multi_hand_landmarks:
        for hand_landmarks in result.multi_hand_landmarks:
            mp_drawing.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)

            # Get landmarks of index finger and wrist
            index_finger_y = hand_landmarks.landmark[8].y
            wrist_y = hand_landmarks.landmark[0].y

            # If index finger is above wrist (y decreases upward in MediaPipe), hand is raised
            if index_finger_y < wrist_y - HAND_RAISE_Y_MARGIN:
                if hand_raised_start_time == 0.0:
                    hand_raised_start_time = current_time
                    print("Hand raise detected - starting timer")

                hand_raised_frames += 1
                hand_lowered_frames = 0

                # Require a steady raised hand before stopping speech
                if current_time - hand_raised_start_time >= HAND_DETECTION_MIN_SECONDS and hand_raised_frames >= HAND_RAISE_MIN_FRAMES:
                    hand_raised_now = True
                    break
            else:
                # Hand exists but is lowered; require a few frames before resume.
                hand_raised_start_time = 0.0
                hand_raised_frames = 0
                hand_lowered_frames += 1
    else:
        # No hand landmarks; do not trigger pause.
        hand_raised_start_time = 0.0
        hand_raised_frames = 0
        hand_lowered_frames += 1

    with hand_state_lock:
        if hand_raised_now:
            if not pause_speech and current_time - last_hand_detection_time >= HAND_DETECTION_COOLDOWN:
                print(f"Hand raised confirmed after {hand_raised_frames} frames -> pause_speech=True")
                pause_speech = True
                speech_paused = True
                last_hand_detection_time = current_time
            return True

        if pause_speech and hand_lowered_frames >= HAND_LOWER_MIN_FRAMES:
            print(f"Hand lowered for {hand_lowered_frames} frames -> pause_speech=False")
            pause_speech = False
            speech_paused = False
            hand_lowered_frames = 0

        if current_time - last_detection_log_time >= DETECTION_LOG_INTERVAL_SECONDS:
            print(
                f"Hand status: raised_frames={hand_raised_frames}, lowered_frames={hand_lowered_frames}, "
                f"pause_speech={pause_speech}"
            )
            last_detection_log_time = current_time

        return False

# Authentication routes
@app.route('/login', methods=['GET', 'POST'])
def login_page():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = authenticate_user(username, password)
        if user:
            session.permanent = True
            session['user'] = {
                'username': user['username'],
                'email': user['email'],
                'role': user['role']
            }
            return redirect(url_for('index'))
        else:
            return render_template('login.html', error='Invalid username or password')
    
    return render_template('login.html')

@app.route('/signup', methods=['POST'])
def signup():
    username = request.form.get('username')
    email = request.form.get('email')
    password = request.form.get('password')
    role = request.form.get('role')
    
    success, message = register_user(username, email, password, role)
    if success:
        session.permanent = True
        session['user'] = {
            'username': username,
            'email': email,
            'role': role
        }
        return redirect(url_for('index'))
    else:
        return render_template('login.html', error=message)

@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('login_page'))

@app.route("/")
@login_required
def index():
    """Render the homepage."""
    user = session.get('user', {})
    return render_template("index.html", user=user)


@app.route("/handle-query", methods=["POST"])
@login_required
def handle():
    """Handle a direct text query from the user"""
    global current_explanation, speech_queue, speech_paused, stop_speaking, pause_speech
    
    data = request.get_json()
    query = data.get("query")
    
    if query:
        if query.lower() == "continue" and speech_paused:
            # Resume speaking from where it was paused
            stop_speaking = False
            pause_speech = False
            resume_speech_if_needed()
            return jsonify({"response": "Resuming explanation where it left off."})
        else:
            # Get conversation history for context
            context = get_response_context()
            
            # Process new query with context
            model = genai.GenerativeModel(GEMINI_MODEL)
            
            # Include context in prompt if available
            prompt = query
            if context:
                prompt = f"{context}\nNew question: {query}"
            
            response = model.generate_content(prompt)
            current_explanation = response.text if hasattr(response, 'text') else "I couldn't generate a response."
            
            # Save the response to CSV
            save_response_to_csv(query, current_explanation)

            if speech_paused:
                original_queue = speech_queue.copy() if speech_queue else []
                speak_answer_and_resume(current_explanation, original_queue)
                return jsonify({
                    "response": current_explanation,
                    "resuming": True
                })

            # Clear previous queue and set up new one
            speech_queue = []
            speech_paused = False
            stop_speaking = False
            pause_speech = False
            speak_text(current_explanation)

            return jsonify({"response": current_explanation})
            
    return jsonify({"error": "No query provided"}), 400


@app.route("/start-conversation", methods=["POST"])
@login_required
def start_conversation():
    """Start AI conversation using speech-to-text and Gemini AI."""
    global stop_speaking, current_explanation, speech_paused, speech_queue, pause_speech

    stop_speaking = False  # Reset flag
    pause_speech = False
    recognizer = sr.Recognizer()

    with sr.Microphone() as source:
        recognizer.adjust_for_ambient_noise(source, duration=1)
        try:
            print("Listening... Speak now.")
            audio = recognizer.listen(source, timeout=5, phrase_time_limit=10)

            user_text = recognizer.recognize_google(audio)
            print(f"User said: {user_text}")

            # Check if user wants to resume paused explanation
            if user_text.lower() == "continue" and speech_paused:
                stop_speaking = False
                pause_speech = False
                print("Resuming explanation...")
                resume_speech_if_needed()
                return jsonify({"response": "Resuming explanation."})

            # Get conversation history context
            context = get_response_context()
            
            # Get response from Gemini AI
            model = genai.GenerativeModel(GEMINI_MODEL)
            
            # Include context in prompt if available
            prompt = user_text
            if context:
                prompt = f"{context}\nNew question: {user_text}"
                
            response = model.generate_content(prompt)

            # Extract response text
            current_explanation = response.text if hasattr(response, 'text') else "I couldn't generate a response."
            
            # Save to CSV
            save_response_to_csv(user_text, current_explanation)

            print(f"AI Response: {current_explanation}")
            
            if speech_paused:
                original_queue = speech_queue.copy() if speech_queue else []
                speak_answer_and_resume(current_explanation, original_queue)
                return jsonify({
                    "response": current_explanation,
                    "resuming": True
                })

            # Clear previous queue if any
            speech_queue = []
            speech_paused = False

            if not stop_speaking:
                speak_text(current_explanation)

            return jsonify({"response": current_explanation})

        except sr.WaitTimeoutError:
            return jsonify({"error": "No speech detected. Please try again."})
        except sr.UnknownValueError:
            return jsonify({"error": "Speech not understood, try again."})
        except sr.RequestError:
            return jsonify({"error": "Speech Recognition failed. Check internet."})
        except google_api_exceptions.GoogleAPIError as e:
            return jsonify({"error": f"Gemini AI error: {str(e)}"})
        except Exception as e:
            return jsonify({"error": f"Unexpected error: {str(e)}"})


@app.route("/detect-hand", methods=["POST"])
@login_required
def detect_hand_route():
    """Receives webcam frame and detects if a hand is raised."""
    global pause_speech, speech_paused
    data = request.get_json()
    frame_data = data.get("frame")

    if frame_data:
        # Decode base64 image
        encoded_data = frame_data.split(",")[1]
        nparr = np.frombuffer(base64.b64decode(encoded_data), np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        was_paused = pause_speech
        hand_raised = detect_hand(frame)

        # Resume only when detection logic has explicitly lowered the pause flag.
        if was_paused and not pause_speech:
            print("Speech resume triggered by lowered hand.")
            resume_speech_if_needed()

        return jsonify({"hand_detected": hand_raised, "speech_paused": pause_speech})

    return jsonify({"error": "Invalid frame data"}), 400


@app.route("/handle-hand-query", methods=["POST"])
@login_required
def handle_hand_query():
    """Handle user query after hand is raised to pause explanation"""
    global stop_speaking, current_explanation, speech_paused, speech_queue, pause_speech
    
    data = request.get_json()
    query = data.get("query")
    
    if not speech_paused:
        return jsonify({"error": "No paused explanation to handle"}), 400
        
    if query:
        # Get conversation history context for better responses
        context = get_response_context()
        
        # Process the user's query raised during the explanation
        model = genai.GenerativeModel(GEMINI_MODEL)
        
        # Include context in prompt if available
        prompt = query
        if context:
            prompt = f"{context}\nHand raised question: {query}"
            
        response = model.generate_content(prompt)
        explanation = response.text if hasattr(response, 'text') else "I couldn't answer that question."
        
        # Save the hand-raised question and response to CSV with the hand-raised flag
        save_response_to_csv(query, explanation, is_hand_raised=True)
        
        # Make a copy of the current speech queue before modifying it
        with speech_lock:
            original_queue = speech_queue.copy() if speech_queue else []

        print("User asked during explanation: " + query)

        # Speak the answer, then resume the original queue
        stop_speaking = False
        pause_speech = False
        speech_paused = False
        speak_answer_and_resume(explanation, original_queue)
        
        return jsonify({
            "response": explanation,
            "original_paused": False,
            "resuming": True,
            "question_asked": query
        })
        
    return jsonify({"error": "No query provided"}), 400


@app.route("/get-conversation-history", methods=["GET"])
@login_required
def get_conversation_history():
    """Retrieve conversation history from CSV file"""
    try:
        # Get the number of responses to retrieve (default to 10)
        limit = request.args.get('limit', default=10, type=int)
        
        # Retrieve previous responses
        responses = get_previous_responses(limit)
        
        return jsonify({
            "success": True,
            "history": responses
        })
    except Exception as e:
        print(f"Error retrieving conversation history: {str(e)}")
        return jsonify({
            "success": False,
            "error": "Failed to retrieve conversation history"
        }), 500


if __name__ == "__main__":
    # Disable the reloader to avoid duplicate processes interfering with TTS.
    app.run(debug=True, use_reloader=False)
