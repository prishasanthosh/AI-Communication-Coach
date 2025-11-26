from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any


# -------------------------------------------------------------
# POST /sessions/start
# -------------------------------------------------------------
class StartSessionRequest(BaseModel):
    user_id: str = Field(..., description="User ID for the session")
    level: str = Field(..., description="Proficiency level (beginner/intermediate/advanced)")
    topic: Optional[str] = Field(None, description="Optional conversation topic")


class StartSessionResponse(BaseModel):
    session_id: str = Field(..., description="Unique session identifier")
    webrtc_offer: str = Field(..., description="SDP offer for initializing WebRTC connection")


# -------------------------------------------------------------
# POST /sessions/{session_id}/webrtc-answer
# -------------------------------------------------------------
class WebRTCAnswerRequest(BaseModel):
    sdp_answer: str = Field(..., description="Client-generated SDP answer")


# -------------------------------------------------------------
# POST /sessions/{session_id}/ice-candidate
# -------------------------------------------------------------
class ICECandidateRequest(BaseModel):
    candidate: Dict[str, Any] = Field(..., description="ICE candidate object")


# -------------------------------------------------------------
# POST /sessions/{session_id}/stop
# -------------------------------------------------------------
class StopSessionResponse(BaseModel):
    status: str = Field(..., description="Status of the stopped session")


# -------------------------------------------------------------
# GET /sessions/{session_id}/audio-messages
# -------------------------------------------------------------
class AudioMessage(BaseModel):
    role: str = Field(..., description="Role: 'user' or 'assistant'")
    audio: str = Field(..., description="Base64-encoded audio data")
    timestamp: float = Field(..., description="Timestamp of the audio chunk")
    duration_ms: int = Field(..., description="Length of the audio chunk in milliseconds")


class AudioMessagesResponse(BaseModel):
    audio_messages: List[AudioMessage] = Field(..., description="List of audio messages")
