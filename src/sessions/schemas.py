from typing import Any

from pydantic import BaseModel, Field


# -------------------------------------------------------------
# POST /sessions/start
# -------------------------------------------------------------
class StartSessionRequest(BaseModel):
    user_id: str = Field(..., description="User ID for the session")
    level: str = Field(
        ..., description="Proficiency level (beginner/intermediate/advanced)"
    )
    topic: str | None = Field(None, description="Optional conversation topic")
    existing_scenario: dict[str, Any] | None = Field(
        None, description="Optional existing scenario to reuse"
    )


class StartSessionResponse(BaseModel):
    session_id: str = Field(..., description="Unique session identifier")
    webrtc_offer: str = Field(
        ..., description="SDP offer for initializing WebRTC connection"
    )
    scenario: dict[str, Any] | None = Field(
        None, description="Generated scenario details"
    )


# -------------------------------------------------------------
# POST /sessions/{session_id}/webrtc-answer
# -------------------------------------------------------------
class WebRTCAnswerRequest(BaseModel):
    sdp: str = Field(..., description="Client-generated SDP answer")


# -------------------------------------------------------------
# POST /sessions/{session_id}/ice-candidate
# -------------------------------------------------------------
class ICECandidateRequest(BaseModel):
    candidate: dict[str, Any] = Field(..., description="ICE candidate object")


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
    duration_ms: int = Field(
        ..., description="Length of the audio chunk in milliseconds"
    )


class AudioMessagesResponse(BaseModel):
    audio_messages: list[AudioMessage] = Field(
        ..., description="List of audio messages"
    )
