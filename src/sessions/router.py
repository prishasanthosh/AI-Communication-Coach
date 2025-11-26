from fastapi import APIRouter, HTTPException
from src.sessions.schemas import (
    SessionStartRequest, SessionStartResponse,
    WebRTCAnswerRequest, IceCandidateRequest,
    AudioMessagesResponse
)
from src.sessions import service

router = APIRouter(prefix="/sessions", tags=["sessions"])

@router.post("/start", response_model=SessionStartResponse)
async def start_session(body: SessionStartRequest):
    session_id, offer = await service.create_session(
        body.user_id, body.level, body.topic
    )
    return {"session_id": session_id, "webrtc_offer": offer}

@router.post("/{session_id}/webrtc-answer")
async def post_answer(session_id: str, req: WebRTCAnswerRequest):
    await service.handle_webrtc_answer(session_id, req.sdp_answer)
    return {"status": "ok"}

@router.post("/{session_id}/ice-candidate")
async def post_candidate(session_id: str, req: IceCandidateRequest):
    await service.handle_ice_candidate(session_id, req.candidate)
    return {"status": "ok"}

@router.post("/{session_id}/stop")
async def stop_session(session_id: str):
    await service.stop_session(session_id)
    return {"status": "stopped"}

@router.get("/{session_id}/audio-messages", response_model=AudioMessagesResponse)
async def get_audio_msgs(session_id: str):
    session = service.active_sessions.get(session_id)
    if not session:
        raise HTTPException(404, "Session not found")

    return {"audio_messages": session["audio_messages"]}
