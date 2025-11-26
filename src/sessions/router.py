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
    session_id = await service.create_session(body.user_id, body.level, body.topic)

    # TODO replace placeholder with real Pipecat offer
    offer = "PLACEHOLDER_SDP_OFFER"

    return {"session_id": session_id, "webrtc_offer": offer}

@router.post("/{session_id}/webrtc-answer")
async def post_answer(session_id: str, body: WebRTCAnswerRequest):
    await service.handle_webrtc_answer(session_id, body.sdp_answer)
    return {"status": "ok"}

@router.post("/{session_id}/ice-candidate")
async def post_candidate(session_id: str, body: IceCandidateRequest):
    await service.handle_ice_candidate(session_id, body.candidate)
    return {"status": "ok"}

@router.post("/{session_id}/stop")
async def stop_session(session_id: str):
    await service.stop_session(session_id)
    return {"status": "stopped"}

@router.get("/{session_id}/audio-messages", response_model=AudioMessagesResponse)
async def get_audio(session_id: str):
    session = service.active_sessions.get(session_id)
    if not session:
        raise HTTPException(404, "Session not found")
    return {"audio_messages": session["audio_messages"]}
