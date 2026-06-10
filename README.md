# AI Communication Coach

An AI-powered English communication training platform that helps users improve their spoken communication skills through realistic voice-based roleplay sessions and personalized feedback.

## 🌟 Overview

AI Communication Coach acts as a virtual conversation partner, enabling users to practice real-world professional conversations in a safe environment. The system generates dynamic roleplay scenarios based on the user's industry, role, and proficiency level, then provides detailed feedback to help improve communication skills.

## ✨ Features

### 🎙️ Real-Time Voice Conversations

* Low-latency voice interaction using WebRTC
* Natural conversational experience with an AI coach
* Industry-specific roleplay sessions

### 🎯 Dynamic Scenario Generation

* Personalized scenarios based on:

  * Industry
  * Job Role
  * Proficiency Level
* Beginner, Intermediate, and Advanced difficulty levels

### 🤖 AI-Powered Coaching

* Acts as a realistic conversation partner
* Guides discussions naturally
* Adapts questions based on user responses

### 📊 Performance Analysis

After each session, users receive detailed feedback on:

* **Fluency** – Speaking pace and filler word usage
* **Pronunciation** – Mispronounced words and accuracy insights
* **Grammar** – Error detection and corrections
* **Vocabulary** – Suggestions for more professional alternatives

### ⏱️ Session Tracking

* Live session timer
* Structured post-session reports
* Progress-focused feedback

## 🛠️ Tech Stack

### Frontend

* React
* WebRTC
* CSS

### Backend

* Python
* FastAPI
* Pipecat
* aiortc

### AI

* Google Gemini 2.0 Flash

## 🚀 How It Works

1. User selects their industry, role, and proficiency level.
2. The AI generates a customized communication scenario.
3. A real-time voice session begins using WebRTC.
4. The AI coach conducts the conversation naturally.
5. The session is analyzed upon completion.
6. Detailed feedback is presented to the user.

## ⚙️ Getting Started

### Backend

```bash
cd backend
uv sync
uv run uvicorn src.main:app --reload
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

## 🔮 Future Enhancements

* Session history and progress tracking
* Personalized learning paths
* Industry-specific communication modules
* Advanced pronunciation scoring
* Multi-language support

## 🎯 Goal

To provide an accessible and intelligent platform for improving professional communication skills through realistic AI-driven conversation practice.
