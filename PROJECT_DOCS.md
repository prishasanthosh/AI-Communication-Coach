# AI Communication Coach - Project Documentation

This document provides a comprehensive overview of the AI Communication Coach project, explaining the technology choices and providing simple instructions on how to run both the frontend and backend.

## 1. Project Overview

The **AI Communication Coach** is a real-time, voice-interactive application designed to help users practice professional conversations. 
- **Core Function:** Simulates workplace scenarios (e.g., job interviews, difficult conversations) where the user talks to an AI coach.
- **Key Features:** Real-time voice interaction, dynamic scenario generation, and detailed post-session feedback on fluency, grammar, and vocabulary.

## 2. Technology Stack (What & Why?)

### Backend (Python)

| Technology | Purpose | Why we used it? |
| :--- | :--- | :--- |
| **FastAPI** | Web Framework | Built for speed and async capabilities, perfect for handling simultaneous WebRTC connections and API requests. |
| **Pipecat** | Real-time AI Framework | Orchestrates the complex "pipeline" of Voice Activity Detection (VAD), LLM processing, and Text-to-Speech (TTS) to ensuring ultra-low latency. |
| **Google Gemini Live** | Intelligence Model | We use the `gemini-2.0-flash-exp` (multimodal) model. It natively understands audio and generates text/audio, providing a more natural conversational flow than traditional Speech-to-Text -> LLM -> Text-to-Speech chains. |
| **aiortc** | WebRTC for Python | Enables the Python backend to establish real-time media channels (Audio/Data) with the browser. |
| **Uvicorn** | ASGI Server | High-performance server to run the FastAPI application. |

### Frontend (JavaScript)

| Technology | Purpose | Why we used it? |
| :--- | :--- | :--- |
| **React (Vite)** | UI Framework | Manages the interactive state of the application (connection status, live feedback, scenario cards) efficiently. |
| **WebRTC API** | Browser Audio | Native browser API used to capture the user's microphone and play back the AI's response with minimal delay. |
| **Vanilla CSS** | Styling | Custom, lightweight styling to ensure a clean, professional look without the overhead of heavy UI libraries. |

---

## 3. How to Run the Project

You will need two separate terminals open: one for the backend (server) and one for the frontend (client).

### Step A: Start the Backend (Server)

1.  Open your **Command Prompt** or **Terminal**.
2.  Navigate to the project root directory:
    ```bash
    cd c:\Users\sandy\payload_ai\ai-coach-gen-ai
    ```
3.  Ensure your virtual environment is active (if applicable) and dependencies are installed.
4.  Run the server using Uvicorn:
    ```bash
    uvicorn src.main:app --reload --port 8000
    ```
    *You should see logs indicating the server started at `http://127.0.0.1:8000`.*

### Step B: Start the Frontend (Client)

1.  Open a **second** terminal window.
2.  Navigate to the frontend directory:
    ```bash
    cd c:\Users\sandy\payload_ai\ai-coach-gen-ai\frontend
    ```
3.  Install dependencies (only required the first time):
    ```bash
    npm install
    ```
4.  Start the development server:
    ```bash
    npm run dev
    ```
5.  Open your web browser and go to the link shown (usually `http://localhost:5173`).

---

## 4. How to Use the App

1.  **Start Session**: Fill in your profile (optional) and click **"Start Practice Session"**.
2.  **Scenario**: A scenario card will appear. The AI will greet you and explain the situation.
3.  **Conversing**: Speak naturally into your microphone. The AI will listen and respond in real-time.
4.  **End Session**: When you are done, click **"End Conversation"**.
5.  **Feedback**: Wait a moment for the analysis. A detailed feedback report will appear showing your scores, fluency metrics, and suggestions for improvement.
6.  **Repeat**: You can choose to **Practice Same Scenario** again or start a completely **New Scenario**.
