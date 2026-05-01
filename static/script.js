const videoElement = document.getElementById("camera-feed");
const overlayCanvas = document.getElementById("camera-overlay");
const overlayCtx = overlayCanvas.getContext("2d");
const startButton = document.getElementById("start-button");
const historyButton = document.getElementById("history-button");
const responseText = document.getElementById("response");
const historyContainer = document.getElementById("history-container");
const historyContent = document.getElementById("history-content");

let previousExplanation = "";
let camera;
let hands;
let handDetectionActive = false;
let isExplanationPaused = false;
let lastHandDetectionTime = 0;
const HAND_DETECTION_COOLDOWN = 3000; // Cooldown period in milliseconds
let isHistoryVisible = false;
let lastOverlayLogTime = 0;

function resizeOverlayToVideo() {
    // Keep drawing surface in source pixel space for accurate bbox mapping.
    if (!videoElement.videoWidth || !videoElement.videoHeight) return;
    if (
        overlayCanvas.width !== videoElement.videoWidth ||
        overlayCanvas.height !== videoElement.videoHeight
    ) {
        overlayCanvas.width = videoElement.videoWidth;
        overlayCanvas.height = videoElement.videoHeight;
    }
}

function drawHandOverlay(results) {
    resizeOverlayToVideo();
    overlayCtx.clearRect(0, 0, overlayCanvas.width, overlayCanvas.height);

    const handLandmarks = results.multiHandLandmarks || [];
    const now = Date.now();
    if (now - lastOverlayLogTime > 1000) {
        console.log(`[Overlay] hands=${handLandmarks.length}`);
        lastOverlayLogTime = now;
    }

    handLandmarks.forEach((landmarks, handIndex) => {
        const xs = landmarks.map(lm => lm.x);
        const ys = landmarks.map(lm => lm.y);

        let xMin = Math.floor(Math.min(...xs) * overlayCanvas.width);
        let xMax = Math.ceil(Math.max(...xs) * overlayCanvas.width);
        let yMin = Math.floor(Math.min(...ys) * overlayCanvas.height);
        let yMax = Math.ceil(Math.max(...ys) * overlayCanvas.height);

        // Expand and clamp box for visibility near edges.
        const pad = 12;
        xMin = Math.max(0, xMin - pad);
        yMin = Math.max(0, yMin - pad);
        xMax = Math.min(overlayCanvas.width - 1, xMax + pad);
        yMax = Math.min(overlayCanvas.height - 1, yMax + pad);

        if (xMax <= xMin) xMax = Math.min(overlayCanvas.width - 1, xMin + 2);
        if (yMax <= yMin) yMax = Math.min(overlayCanvas.height - 1, yMin + 2);

        const wristY = landmarks[0].y;
        const indexTipY = landmarks[8].y;
        const raised = indexTipY < wristY;
        const color = raised ? "#00FF00" : "#FF0000";

        // Always draw rectangle whenever a hand exists.
        overlayCtx.strokeStyle = color;
        overlayCtx.lineWidth = 3;
        overlayCtx.strokeRect(xMin, yMin, xMax - xMin, yMax - yMin);

        overlayCtx.fillStyle = color;
        overlayCtx.font = "18px Poppins";
        overlayCtx.fillText(
            `${raised ? "Hand Raised" : "Hand Not Raised"} [${handIndex + 1}]`,
            xMin,
            Math.max(24, yMin - 8)
        );

        if (now - lastOverlayLogTime > 1000) {
            console.log(
                `[Overlay] box=(${xMin},${yMin})-(${xMax},${yMax}), wrist.y=${wristY.toFixed(3)}, index.y=${indexTipY.toFixed(3)}`
            );
        }
    });
}

// Function to start MediaPipe Hand Tracking
function startHandTracking() {
    hands = new Hands({ 
        locateFile: file => `https://cdn.jsdelivr.net/npm/@mediapipe/hands/${file}` 
    });

    hands.setOptions({
        maxNumHands: 2,
        modelComplexity: 1,
        minDetectionConfidence: 0.5,
        minTrackingConfidence: 0.5
    });

    // Add flag to track when we're processing a frame
    let isProcessing = false;

    hands.onResults(results => {
        drawHandOverlay(results);

        if (results.multiHandLandmarks.length > 0) {
            console.log("Hand detected!");
            // Only process if we're not already processing a previous frame
            if (!isProcessing) {
                isProcessing = true;
                checkHandGesture(results.image)
                    .finally(() => {
                        // Reset processing flag when done
                        isProcessing = false;
                    });
            }
        }
    });

    camera = new Camera(videoElement, {
        onFrame: async () => {
            // Only send frames if we're not already processing
            if (!isProcessing) {
                await hands.send({ image: videoElement });
            }
        },
        width: 640,
        height: 480
    });

    camera.start();
    handDetectionActive = true;
}

// Function to send frame to server for hand detection
function checkHandGesture(frame) {
    // Check if we're still in cooldown period
    const currentTime = Date.now();
    if (currentTime - lastHandDetectionTime < HAND_DETECTION_COOLDOWN) {
        return Promise.resolve(); // Still in cooldown period, ignore this detection
    }

    // Create a canvas to get the image data
    const canvas = document.createElement('canvas');
    canvas.width = frame.width;
    canvas.height = frame.height;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(frame, 0, 0);
    
    // Get base64 encoded image
    const imageData = canvas.toDataURL('image/jpeg');
    
    // Send to server and return the promise
    return fetch("/detect-hand", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ frame: imageData })
    })
    .then(response => response.json())
    .then(data => {
        if (data.hand_detected && !isExplanationPaused) {
            isExplanationPaused = true;
            lastHandDetectionTime = currentTime; // Update last detection time
            handleHandDetection();
        }
    })
    .catch(error => console.error("Error checking hand gesture:", error));
}

// Function to handle speech-to-text and AI response
function startConversation() {
    fetch("/start-conversation", { method: "POST" })
        .then(response => response.json())
        .then(data => {
            if (data.response) {
                responseText.innerText = data.response;
                previousExplanation = data.response;
            } else if (data.error) {
                responseText.innerText = "Error: " + data.error;
            } else {
                responseText.innerText = "Error: Could not start conversation.";
            }
        });
}

// Function to handle user query when hand is raised
function handleHandDetection() {
    let userQuery = prompt("Hand detected! The explanation is paused. Please ask your question or type 'continue' to resume:");
    
    if (userQuery) {
        if (userQuery.toLowerCase() === 'continue') {
            // Resume the explanation
            resumeExplanation();
        } else {
            // Process new question
            fetch("/handle-hand-query", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ query: userQuery })
            })
            .then(response => response.json())
            .then(data => {
                if (data.response) {
                    // Clear previous UI display and show the question and answer
                    responseText.innerText = "Question raised: " + userQuery + "\n\nAnswer: " + data.response;
                    
                    // Handle automatic resumption if the server indicates it's resuming
                    if (data.resuming) {
                        isExplanationPaused = false;
                        setTimeout(() => {
                            responseText.innerText += "\n\n[System is speaking the answer and will automatically resume the previous explanation...]";
                        }, 1000);
                    }
                } else if (data.error) {
                    responseText.innerText = "Error: " + data.error;
                    isExplanationPaused = false; // Reset pause state
                }
            })
            .catch(error => {
                console.error("Error handling query:", error);
                isExplanationPaused = false; // Reset pause state
            });
        }
    } else {
        // User cancelled the prompt, keep paused
        responseText.innerText += "\n\n[Explanation paused. Say 'continue' to resume]";
    }
}

// Function to resume paused explanation
function resumeExplanation() {
    fetch("/handle-query", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: "continue" })
    })
    .then(response => response.json())
    .then(data => {
        responseText.innerText = previousExplanation + "\n\n[Resuming explanation...]";
        isExplanationPaused = false;
    })
    .catch(error => {
        console.error("Error resuming explanation:", error);
        isExplanationPaused = false;
    });
}

// Function to fetch and display conversation history
function fetchConversationHistory() {
    fetch("/get-conversation-history")
        .then(response => response.json())
        .then(data => {
            if (data.success && data.history) {
                displayConversationHistory(data.history);
            } else {
                historyContent.innerHTML = "<p>No conversation history found or error loading history.</p>";
            }
        })
        .catch(error => {
            console.error("Error fetching conversation history:", error);
            historyContent.innerHTML = "<p>Error loading conversation history. Please try again.</p>";
        });
}

// Function to display conversation history
function displayConversationHistory(history) {
    // Clear previous content
    historyContent.innerHTML = "";
    
    if (history.length === 0) {
        historyContent.innerHTML = "<p>No conversation history found.</p>";
        return;
    }
    
    // Create HTML for each history item
    history.forEach(item => {
        const historyItem = document.createElement("div");
        historyItem.className = "history-item";
        
        // Add hand-raised class if applicable
        if (item.HandRaised === true || item.HandRaised === "True") {
            historyItem.classList.add("hand-raised");
        }
        
        // Format and add timestamp
        const timestamp = document.createElement("div");
        timestamp.className = "history-timestamp";
        timestamp.textContent = item.Timestamp;
        
        // Format and add query
        const query = document.createElement("div");
        query.className = "history-query";
        query.textContent = `Q: ${item.Query}`;
        
        // Format and add response
        const response = document.createElement("div");
        response.className = "history-response";
        response.textContent = `A: ${item.Response}`;
        
        // Assemble the history item
        historyItem.appendChild(timestamp);
        historyItem.appendChild(query);
        historyItem.appendChild(response);
        
        // Add to history content
        historyContent.appendChild(historyItem);
    });
}

// Toggle history visibility
function toggleHistory() {
    isHistoryVisible = !isHistoryVisible;
    
    if (isHistoryVisible) {
        fetchConversationHistory();
        historyContainer.style.display = "block";
        historyButton.textContent = "Hide History";
    } else {
        historyContainer.style.display = "none";
        historyButton.textContent = "View History";
    }
}

// Start conversation when button is clicked
startButton.addEventListener("click", () => {
    startConversation();
    if (!handDetectionActive) {
        startHandTracking();
    }
});

// Toggle history when history button is clicked
historyButton.addEventListener("click", toggleHistory);

// Start camera feed
navigator.mediaDevices.getUserMedia({ video: true })
    .then(stream => {
        videoElement.srcObject = stream;
        videoElement.addEventListener("loadedmetadata", resizeOverlayToVideo);
    })
    .catch(error => console.error("Error accessing camera: ", error));
