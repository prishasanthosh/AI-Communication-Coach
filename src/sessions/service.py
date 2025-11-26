import uuid
import time
import base64
from typing import Dict, Any

from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport
from pipecat.processors.audio.audio_buffer_processor import AudioBufferProcessor
from google import genai

from src.config import settings

active_sessions: Dict[str, Dict[str, Any]] = {}

##############################################
# HELPER: Store audio message
##############################################

async def append_audio(session_id: str, role: str, audio_bytes: bytes, duration_ms: int):
    audio_b64 = base64.b64encode(audio_bytes).decode("utf-8")
    active_sessions[session_id]["audio_messages"].append({
        "role": role,
        "audio": audio_b64,
        "timestamp": time.time(),
        "duration_ms": duration_ms
    })


##############################################
# HELPER: Create Gemini Live client
##############################################

def create_gemini_client():
    return genai.Client(api_key=settings.GEMINI_API_KEY)


##############################################
# CREATE SESSION (called by POST /sessions/start)
##############################################

async def create_session(user_id: str, level: str, topic: str | None):
    session_id = str(uuid.uuid4())

    # create Gemini client
    client = create_gemini_client()

    # audio processor
    audio_processor = AudioBufferProcessor(
        on_user_turn_audio_data=lambda audio, ts, dur: append_audio(session_id, "user", audio, dur),
        on_bot_turn_audio_data=lambda audio, ts, dur: append_audio(session_id, "assistant", audio, dur)
    )

    # WebRTC transport
    transport = SmallWebRTCTransport(
        on_ice_candidate=None,  # you can override if needed
        audio_processor=audio_processor,
    )

    # save session
    active_sessions[session_id] = {
        "user_id": user_id,
        "level": level,
        "topic": topic,
        "audio_messages": [],
        "transport": transport,
        "audio_processor": audio_processor,
        "client": client,
    }

    # Create WebRTC offer SDP
    offer_sdp = await transport.create_offer()

    return session_id, offer_sdp


##############################################
# ANSWER Handler (POST /webrtc-answer)
##############################################

async def handle_webrtc_answer(session_id: str, sdp_answer: str):
    transport = active_sessions[session_id]["transport"]
    await transport.set_answer(sdp_answer)


##############################################
# ICE CANDIDATE Handler (POST /ice-candidate)
##############################################

async def handle_ice_candidate(session_id: str, candidate: dict):
    transport = active_sessions[session_id]["transport"]
    await transport.add_ice_candidate(candidate)


##############################################
# STOP SESSION
##############################################

async def stop_session(session_id: str):
    session = active_sessions.get(session_id)
    if not session:
        return

    transport = session["transport"]
    audio_processor = session["audio_processor"]

    try:
        await audio_processor.stop()
        await transport.stop()
    except:
        pass
