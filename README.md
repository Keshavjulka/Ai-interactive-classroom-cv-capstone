# AI Teacher - AI-Powered Interactive Classroom Assistant

## Overview

The AI Teacher project is an AI-powered interactive classroom assistant designed to enhance the learning experience through intelligent responses and interactive features. This application uses NLP, speech technologies, and computer vision to provide real-time assistance to both educators and students.

## Features

- Interactive Q&A: Users can ask questions and receive instant AI-generated responses.
- Speech Recognition: Supports voice input for a hands-free interaction flow.
- Text-to-Speech Output: Speaks AI responses sentence by sentence using pyttsx3.
- Hand Raise Pause Control: Detects raised hand gesture and pauses speech automatically.
- User Authentication: Secure login and registration workflow.
- Response History: Stores previous interactions for continuity.
- Multi-hand detection support in live camera stream.
- Real-time bounding box overlay with labels on web UI.
- Debounce and cooldown logic to reduce false gesture triggers.
- Gesture confidence and frame-stability improvements.
- Improved project cleanup for GitHub-ready structure.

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

## Usage

- Login: Use the login page to authenticate.
- Ask Questions: Start conversation using voice or text.
- Raise Hand: Raise hand to pause speech during explanation.
- Continue Learning: Lower hand or use continue flow to resume.
- View History: Access previous question-response interactions.
