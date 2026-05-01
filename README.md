# AI Teacher - AI-Powered Interactive Classroom Assistant

## Overview

The AI Teacher project is an AI-powered interactive classroom assistant designed to enhance the learning experience through intelligent responses and interactive features. This application uses NLP, speech technologies, and computer vision to provide real-time assistance to both educators and students.

## Features

- Interactive Q&A: Users can ask questions and receive instant AI-generated responses.
- Speech Recognition: Supports voice input for a hands-free interaction flow.
- Text-to-Speech Output: Speaks AI responses sentence by sentence using pyttsx3.
- Hand Raise Pause Control: Detects raised hand gesture and pauses speech automatically.
- Resume on Hand Lower: Continues explanation when hand is lowered.
- User Authentication: Secure login and registration workflow.
- Response History: Stores previous interactions for continuity.

## New Features

- Multi-hand detection support in live camera stream.
- Real-time bounding box overlay with labels on web UI.
- Debounce and cooldown logic to reduce false gesture triggers.
- Gesture confidence and frame-stability improvements.
- Improved project cleanup for GitHub-ready structure.
- Professional README and setup documentation.

## Project Structure

```text
Ai-interactive-classroom-cv-capstone
├── static
│   ├── css
│   │   └── login.css
│   ├── img
│   │   ├── classroom.svg
│   │   └── education.svg
│   ├── js
│   │   └── login.js
│   └── script.js
├── templates
│   ├── index.html
│   └── login.html
├── app.py
├── auth.py
├── hand_detection.py
├── response_history.py
├── requirements.txt
├── .env.example
├── .gitignore
├── users.example.csv
└── README.md
```

## Setup Instructions

### 1) Clone the Repository

```bash
git clone https://github.com/Keshavjulka/Ai-interactive-classroom-cv-capstone.git
cd Ai-interactive-classroom-cv-capstone
```

### 2) Create and Activate Virtual Environment

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3) Install Dependencies

```bash
pip install -r requirements.txt
```

### 4) Environment Variables

Create a `.env` file from `.env.example` and set your API key:

```env
GENAI_API_KEY=your_gemini_api_key_here
```

### 5) Local Users File

Create `users.csv` using `users.example.csv` format, or register users from the app UI.

## Run the Application

### Web Application

```bash
python app.py
```

Open in browser:

`http://127.0.0.1:5000`

### Standalone Computer Vision Inference

```bash
python hand_detection.py
```

Press `q` to exit the OpenCV window.

## Usage

- Login: Use the login page to authenticate.
- Ask Questions: Start conversation using voice or text.
- Raise Hand: Raise hand to pause speech during explanation.
- Continue Learning: Lower hand or use continue flow to resume.
- View History: Access previous question-response interactions.

## Gesture Methodology

- Landmark 8: Index finger tip
- Landmark 0: Wrist
- Hand Raised Condition: `index_tip.y < wrist.y - margin`
- Coordinate System Note: y-value increases downward in image space

## Notes

- Do not commit `.env` and `users.csv`.
- Runtime files such as `responses_*.csv` are ignored by `.gitignore`.
- This project is optimized for a Computer Vision capstone demo and presentation.
