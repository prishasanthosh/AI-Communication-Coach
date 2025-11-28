import logging

from fastapi import APIRouter, HTTPException, Request, status

from src.sessions import service
from src.sessions.schemas import (
    AudioMessagesResponse,
    ICECandidateRequest,
    StartSessionRequest,
    StartSessionResponse,
    StopSessionResponse,
    WebRTCAnswerRequest,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/sessions", tags=["sessions"])


# -------------------------------------------------------------
# POST /sessions/start
# -------------------------------------------------------------
@router.post(
    "/start", response_model=StartSessionResponse, status_code=status.HTTP_200_OK
)
async def start_session(req: StartSessionRequest, request: Request):
    logger.info(
        "[ROUTER] POST /sessions/start called with"
        " user_id={req.user_id}, level={req.level}, topic={req.topic}"
    )
    logger.info(f"[ROUTER] Request headers: {dict(request.headers)}")

    try:
        logger.info("[ROUTER] Calling service.start_session...")
        result = await service.start_session(
            user_id=req.user_id, level=req.level, topic=req.topic
        )
        logger.info(f"[ROUTER] Session started successfully: {result['session_id']}")
        return StartSessionResponse(
            session_id=result["session_id"], webrtc_offer=result["webrtc_offer"]
        )
    except ValueError as e:
        # Configuration errors (e.g., missing API key)
        logger.error(f"[ROUTER] ValueError in start_session: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        # Log the full error for debugging
        import traceback

        logger.error(f"[ROUTER] Exception in start_session: {str(e)}")
        logger.error(f"[ROUTER] Traceback: {traceback.format_exc()}")
        raise HTTPException(
            status_code=500, detail=f"Failed to start session: {str(e)}"
        ) from e


# -------------------------------------------------------------
# POST /sessions/{session_id}/webrtc-answer
# -------------------------------------------------------------
@router.post("/{session_id}/webrtc-answer", status_code=status.HTTP_200_OK)
async def webrtc_answer(session_id: str, req: WebRTCAnswerRequest):
    logger.info(f"[ROUTER] POST /sessions/{session_id}/webrtc-answer called")
    try:
        await service.handle_webrtc_answer(session_id, req.sdp_answer)
        logger.info(f"[ROUTER] WebRTC answer processed for session {session_id}")
        return {"status": "answer_received"}
    except ValueError as e:
        logger.error(f"[ROUTER] ValueError in webrtc_answer: {str(e)}")
        raise HTTPException(status_code=404, detail=str(e)) from e
    except Exception as e:
        logger.error(f"[ROUTER] Exception in webrtc_answer: {str(e)}")
        raise HTTPException(
            status_code=500, detail=f"Failed to handle WebRTC answer: {str(e)}"
        ) from e


# -------------------------------------------------------------
# POST /sessions/{session_id}/ice-candidate
# -------------------------------------------------------------
@router.post("/{session_id}/ice-candidate", status_code=status.HTTP_200_OK)
async def ice_candidate(session_id: str, req: ICECandidateRequest):
    logger.info(f"[ROUTER] POST /sessions/{session_id}/ice-candidate called")
    try:
        await service.handle_ice_candidate(session_id, req.candidate)
        return {"status": "candidate_received"}
    except ValueError as e:
        logger.error(f"[ROUTER] ValueError in ice_candidate: {str(e)}")
        raise HTTPException(status_code=404, detail=str(e)) from e
    except Exception as e:
        logger.error(f"[ROUTER] Exception in ice_candidate: {str(e)}")
        raise HTTPException(
            status_code=500, detail=f"Failed to handle ICE candidate: {str(e)}"
        ) from e


# -------------------------------------------------------------
# POST /sessions/{session_id}/stop
# -------------------------------------------------------------
@router.post("/{session_id}/stop", response_model=StopSessionResponse)
async def stop_session(session_id: str):
    try:
        result = await service.stop_session(session_id)
        return StopSessionResponse(status=result["status"])
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=500,
                            detail=f"Failed to stop session: {str(e)}") from e


# -------------------------------------------------------------
# GET /sessions/{session_id}/audio-messages
# -------------------------------------------------------------
@router.get("/{session_id}/audio-messages", response_model=AudioMessagesResponse)
async def audio_messages(session_id: str):
    try:
        result = await service.get_audio_messages(session_id)
        return AudioMessagesResponse(audio_messages=result["audio_messages"])
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to get audio messages: {str(e)}"
        ) from e
