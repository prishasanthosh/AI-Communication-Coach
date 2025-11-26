from fastapi import APIRouter, HTTPException
from fastapi import status

from src.sessions.schemas import (
    StartSessionRequest,
    StartSessionResponse,
    WebRTCAnswerRequest,
    ICECandidateRequest,
    AudioMessagesResponse,
    StopSessionResponse
)
from src.sessions import service

router = APIRouter(prefix="/sessions", tags=["sessions"])


# -------------------------------------------------------------
# POST /sessions/start
# -------------------------------------------------------------
@router.post("/start", response_model=StartSessionResponse, status_code=status.HTTP_200_OK)
async def start_session(req: StartSessionRequest):
    try:
        result = await service.start_session(
            user_id=req.user_id,
            level=req.level,
            topic=req.topic
        )
        return StartSessionResponse(
            session_id=result["session_id"],
            webrtc_offer=result["webrtc_offer"]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# -------------------------------------------------------------
# POST /sessions/{session_id}/webrtc-answer
# -------------------------------------------------------------
@router.post("/{session_id}/webrtc-answer", status_code=status.HTTP_200_OK)
async def webrtc_answer(session_id: str, req: WebRTCAnswerRequest):
    try:
        await service.handle_webrtc_answer(session_id, req.sdp_answer)
        return {"status": "answer_received"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# -------------------------------------------------------------
# POST /sessions/{session_id}/ice-candidate
# -------------------------------------------------------------
@router.post("/{session_id}/ice-candidate", status_code=status.HTTP_200_OK)
async def ice_candidate(session_id: str, req: ICECandidateRequest):
    try:
        await service.handle_ice_candidate(session_id, req.candidate)
        return {"status": "candidate_received"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# -------------------------------------------------------------
# POST /sessions/{session_id}/stop
# -------------------------------------------------------------
@router.post("/{session_id}/stop", response_model=StopSessionResponse)
async def stop_session(session_id: str):
    try:
        result = await service.stop_session(session_id)
        return StopSessionResponse(status=result["status"])
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# -------------------------------------------------------------
# GET /sessions/{session_id}/audio-messages
# -------------------------------------------------------------
@router.get("/{session_id}/audio-messages", response_model=AudioMessagesResponse)
async def audio_messages(session_id: str):
    try:
        result = await service.get_audio_messages(session_id)
        return AudioMessagesResponse(audio_messages=result["audio_messages"])
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
