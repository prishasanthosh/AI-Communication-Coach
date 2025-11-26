import asyncio
import base64
import time
import uuid
from typing import Dict, Any

from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport
from pipecat.processors.audio.audio_buffer_processor import AudioBufferProcessor
from pipecat.services.google.gemini_live.llm import GeminiLiveLLMService
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.pipeline import Pipeline
from pipecat.observers.base_observer import BaseObserver


# -------------------------------------------------------------
# Global in-memory session storage 
# -------------------------------------------------------------
active_sessions: Dict[str, Dict[str, Any]] = {}


# -------------------------------------------------------------
# Observer to capture user + assistant audio
# -------------------------------------------------------------
class AudioCaptureObserver(BaseObserver):
    def __init__(self, session_id: str):
        self.session_id = session_id

    async def on_user_turn_audio_data(self, data: bytes, timestamp: float, duration_ms: int):
        """Capture raw user audio."""
        active_sessions[self.session_id]["audio_messages"].append({
            "role": "user",
            "audio": base64.b64encode(data).decode("utf-8"),
            "timestamp": timestamp,
            "duration_ms": duration_ms
        })

    async def on_bot_turn_audio_data(self, data: bytes, timestamp: float, duration_ms: int):
        """Capture raw assistant audio."""
        active_sessions[self.session_id]["audio_messages"].append({
            "role": "assistant",
            "audio": base64.b64encode(data).decode("utf-8"),
            "timestamp": timestamp,
            "duration_ms": duration_ms
        })


# -------------------------------------------------------------
# Start a new session
# -------------------------------------------------------------
async def start_session(user_id: str, level: str, topic: str | None):
    session_id = str(uuid.uuid4())
    print(f"[SESSION] Starting session: {session_id}")

    # 1. Setup Pipecat transport (WebRTC)
    transport = SmallWebRTCTransport()

    # 2. Audio processor for capturing audio
    audio_processor = AudioBufferProcessor(stream_user_audio=True, stream_bot_audio=True)
    audio_observer = AudioCaptureObserver(session_id)
    audio_processor.add_observer(audio_observer)

    # 3. Gemini Live LLM
    llm_service = GeminiLiveLLMService(
        model="gemini-2.5-flash-native-audio-preview-09-2025",
        system_prompt="You are a helpful AI assistant. Keep responses concise and natural."
    )

    # 4. Build processing pipeline
    pipeline = Pipeline([
        audio_processor,
        llm_service,
        transport.output_processor   # Pipecat sends audio → WebRTC
    ])

    runner = PipelineRunner(pipeline)
    runner_task = asyncio.create_task(runner.start())

    # 5. Create SDP offer (WebRTC connection request)
    offer_sdp = await transport.create_offer()

    # 6. Save session details
    active_sessions[session_id] = {
        "user_id": user_id,
        "level": level,
        "topic": topic,
        "audio_messages": [],
        "transport": transport,
        "pipeline_runner": runner,
        "runner_task": runner_task,
        "audio_processor": audio_processor,
        "created_at": time.time(),
    }

    return {
        "session_id": session_id,
        "webrtc_offer": offer_sdp
    }


# -------------------------------------------------------------
# Handle WebRTC Answer from Frontend
# -------------------------------------------------------------
async def handle_webrtc_answer(session_id: str, sdp_answer: str):
    session = active_sessions.get(session_id)
    if not session:
        raise ValueError("Invalid session ID")

    await session["transport"].set_answer(sdp_answer)
    print(f"[SESSION] Answer set for {session_id}")


# -------------------------------------------------------------
# Handle ICE Candidate
# -------------------------------------------------------------
async def handle_ice_candidate(session_id: str, candidate: dict):
    session = active_sessions.get(session_id)
    if not session:
        raise ValueError("Invalid session ID")

    await session["transport"].add_ice_candidate(candidate)


# -------------------------------------------------------------
# Stop session & stop audio recording
# -------------------------------------------------------------
async def stop_session(session_id: str):
    session = active_sessions.get(session_id)
    if not session:
        raise ValueError("Invalid session ID")

    print(f"[SESSION] Stopping session: {session_id}")

    # Stop audio processing
    await session["audio_processor"].stop()

    # Stop pipeline runner
    runner_task = session["runner_task"]
    if runner_task and not runner_task.done():
        runner_task.cancel()

    return {"status": "stopped"}


# -------------------------------------------------------------
# Return collected audio messages
# -------------------------------------------------------------
async def get_audio_messages(session_id: str):
    session = active_sessions.get(session_id)
    if not session:
        raise ValueError("Invalid session ID")

    return {"audio_messages": session["audio_messages"]}
