from pydantic import BaseModel
from typing import Optional, List

class SessionStartRequest(BaseModel):
    user_id: str
    level: str
    topic: Optional[str] = None

class SessionStartResponse(BaseModel):
    session_id: str
    webrtc_offer: str

class WebRTCAnswerRequest(BaseModel):
    sdp_answer: str

class IceCandidateRequest(BaseModel):
    candidate: dict

class AudioMessage(BaseModel):
    role: str
    audio: str
    timestamp: float
    duration_ms: int

class AudioMessagesResponse(BaseModel):
    audio_messages: List[AudioMessage]
