import asyncio
import base64
import logging
import os
import time
import uuid
from typing import Any

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import LLMRunFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.audio.audio_buffer_processor import AudioBufferProcessor
from pipecat.services.google.gemini_live.llm import GeminiLiveLLMService
from pipecat.transports.base_transport import TransportParams

# Pipecat 0.2.0 imports
from pipecat.transports.smallwebrtc.connection import SmallWebRTCConnection
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport

from src.config import settings

logger = logging.getLogger(__name__)

# In-memory sessions
active_sessions: dict[str, dict[str, Any]] = {}


# -------------------------------------------------------------
# START SESSION
# -------------------------------------------------------------
async def start_session(user_id: str, level: str, topic: str | None):
    logger.info(f"[SERVICE] start_session(user_id={user_id})")

    if not settings.GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY is not configured.")

    os.environ["GOOGLE_API_KEY"] = settings.GEMINI_API_KEY

    session_id = str(uuid.uuid4())
    active_sessions[session_id] = {"audio_messages": []}

    logger.info(f"[SERVICE] Session {session_id} starting...")

    try:
        # ---------------------------------------------------------
        # 1. WebRTC Connection
        # ---------------------------------------------------------
        logger.info("[SERVICE] Creating WebRTC connection...")

        webrtc_conn = SmallWebRTCConnection(
            ice_servers=[
                "stun:stun.l.google.com:19302",
                "stun:stun1.l.google.com:19302",
            ]
        )

        # ---------------------------------------------------------
        # 2. VAD Analyzer
        # ---------------------------------------------------------
        vad = SileroVADAnalyzer(params=VADParams(stop_secs=1.0))

        # ---------------------------------------------------------
        # 3. Transport
        # ---------------------------------------------------------
        logger.info("[SERVICE] Creating SmallWebRTCTransport...")

        transport = SmallWebRTCTransport(
            webrtc_connection=webrtc_conn,
            params=TransportParams(
                audio_in_enabled=True,
                audio_out_enabled=True,
                vad_analyzer=vad,
            ),
        )

        # ---------------------------------------------------------
        # 4. AudioBufferProcessor
        # ---------------------------------------------------------
        logger.info("[SERVICE] Creating AudioBufferProcessor...")

        audio_buffer = AudioBufferProcessor(
            num_channels=1, enable_turn_audio=True, user_continuous_stream=True
        )

        # USER AUDIO EVENT
        @audio_buffer.event_handler("on_user_turn_audio_data")
        async def on_user(buffer, audio: bytes, sample_rate: int, channels: int):
            ts = time.time()
            dur = int(len(audio) / (sample_rate * 2) * 1000)
            active_sessions[session_id]["audio_messages"].append(
                {
                    "role": "user",
                    "audio": base64.b64encode(audio).decode(),
                    "timestamp": ts,
                    "duration_ms": dur,
                }
            )
            logger.info(f"[AUDIO] User turn captured ({dur}ms)")

        # BOT AUDIO EVENT
        @audio_buffer.event_handler("on_bot_turn_audio_data")
        async def on_bot(buffer, audio: bytes, sample_rate: int, channels: int):
            ts = time.time()
            dur = int(len(audio) / (sample_rate * 2) * 1000)
            active_sessions[session_id]["audio_messages"].append(
                {
                    "role": "assistant",
                    "audio": base64.b64encode(audio).decode(),
                    "timestamp": ts,
                    "duration_ms": dur,
                }
            )
            logger.info(f"[AUDIO] Bot turn captured ({dur}ms)")

        # ---------------------------------------------------------
        # 5. Gemini Live LLM
        # ---------------------------------------------------------
        logger.info("[SERVICE] Creating GeminiLiveLLMService...")

        llm = GeminiLiveLLMService(
            api_key=settings.GEMINI_API_KEY,
            model="gemini-2.5-flash-native-audio-preview-09-2025",
            system_instruction="You are a helpful assistant. Keep responses natural.",
        )

        # ---------------------------------------------------------
        # 6. Pipeline + Task (mirrors working POC)
        # ---------------------------------------------------------
        logger.info("[SERVICE] Building pipeline...")

        pipeline = Pipeline(
            [
                transport.input(),
                llm,
                transport.output(),
                audio_buffer,
            ]
        )

        task = PipelineTask(
            pipeline,
            params=PipelineParams(
                allow_interruptions=True,
                enable_metrics=False,
            ),
        )

        # Optional: kick off initial LLM run on client connect, and start recording
        @transport.event_handler("on_client_connected")
        async def on_client_connected(transport_obj, client):
            logger.info(f"[SERVICE] Client connected for session {session_id}")
            await audio_buffer.start_recording()
            logger.info(f"[SERVICE] Recording started for session {session_id}")
            await task.queue_frames([LLMRunFrame()])

        @transport.event_handler("on_client_disconnected")
        async def on_client_disconnected(transport_obj, client):
            logger.info(f"[SERVICE] Client disconnected for session {session_id}")
            await task.cancel()

        # ---------------------------------------------------------
        # 7. Runner (Pipecat 0.0.96.dev API - use run(task))
        # ---------------------------------------------------------
        logger.info("[SERVICE] Starting PipelineRunner...")

        runner = PipelineRunner()
        runner_task = asyncio.create_task(runner.run(task))

        # ---------------------------------------------------------
        # 8. SDP Offer (browser needs this)
        # ---------------------------------------------------------
        logger.info("[SERVICE] Creating WebRTC offer...")

        webrtc_conn.pc.addTransceiver("audio", direction="sendrecv")

        offer = await webrtc_conn.pc.createOffer()
        await webrtc_conn.pc.setLocalDescription(offer)

        sdp_offer = webrtc_conn.pc.localDescription.sdp

        if not sdp_offer:
            raise RuntimeError("Failed to generate SDP offer.")

        # Save session
        active_sessions[session_id].update(
            {
                "runner": runner,
                "runner_task": runner_task,
                "task": task,
                "webrtc_connection": webrtc_conn,
                "transport": transport,
                "audio_buffer": audio_buffer,
            }
        )

        logger.info(f"[SERVICE] Session {session_id} started.")

        return {
            "session_id": session_id,
            "webrtc_offer": sdp_offer,
        }

    except Exception:
        logger.exception("[SERVICE] Error starting session")
        del active_sessions[session_id]
        raise


# -------------------------------------------------------------
# WebRTC Answer
# -------------------------------------------------------------
async def handle_webrtc_answer(session_id: str, sdp_answer: str):
    if session_id not in active_sessions:
        raise ValueError("Invalid session ID")

    webrtc_conn = active_sessions[session_id]["webrtc_connection"]

    from aiortc import RTCSessionDescription

    answer = RTCSessionDescription(sdp=sdp_answer, type="answer")

    await webrtc_conn.pc.setRemoteDescription(answer)


# -------------------------------------------------------------
# ICE Candidate
# -------------------------------------------------------------
async def handle_ice_candidate(session_id: str, candidate: dict):
    if session_id not in active_sessions:
        raise ValueError("Invalid session ID")

    webrtc_conn = active_sessions[session_id]["webrtc_connection"]

    try:
        from aiortc import RTCIceCandidate

        # aiortc versions differ on RTCIceCandidate signature; this may raise
        candidate_obj = RTCIceCandidate(
            candidate=candidate["candidate"],
            sdpMid=candidate.get("sdpMid"),
            sdpMLineIndex=candidate.get("sdpMLineIndex"),
        )

        await webrtc_conn.pc.addIceCandidate(candidate_obj)
    except TypeError as e:
        # Known aiortc quirk: some versions expect a different signature but
        # the connection still succeeds. Log and continue without failing.
        logger.warning(f"[SERVICE] ICE candidate TypeError (non-blocking): {e}")
    except Exception:
        logger.exception("[SERVICE] Error handling ICE candidate")
        raise


# -------------------------------------------------------------
# Stop Session
# -------------------------------------------------------------
async def stop_session(session_id: str):
    if session_id not in active_sessions:
        raise ValueError("Invalid session ID")

    task = active_sessions[session_id]["runner_task"]
    if task and not task.done():
        task.cancel()

    return {"status": "stopped"}


# -------------------------------------------------------------
# Get Audio Messages
# -------------------------------------------------------------
async def get_audio_messages(session_id: str):
    if session_id not in active_sessions:
        raise ValueError("Invalid session ID")

    return {"audio_messages": active_sessions[session_id]["audio_messages"]}
