import uuid
import time
from typing import Dict, Any

active_sessions: Dict[str, Dict[str, Any]] = {}

async def create_session(user_id: str, level: str, topic: str | None):
    session_id = str(uuid.uuid4())
    active_sessions[session_id] = {
        "user_id": user_id,
        "level": level,
        "topic": topic,
        "audio_messages": [],
        "webrtc_state": {},
        "created_at": time.time(),
    }
    return session_id

async def append_audio(session_id: str, role: str, audio_b64: str, duration_ms: int):
    active_sessions[session_id]["audio_messages"].append({
        "role": role,
        "audio": audio_b64,
        "timestamp": time.time(),
        "duration_ms": duration_ms,
    })

async def stop_session(session_id: str):
    # Temporary placeholder — will update in Issue #289
    pass

async def handle_webrtc_answer(session_id: str, sdp_answer: str):
    pass

async def handle_ice_candidate(session_id: str, candidate: dict):
    pass
