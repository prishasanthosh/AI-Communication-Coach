import asyncio
import base64
import json
import logging
import os
import time
import uuid
from pathlib import Path
from typing import Any

import aiofiles
from aiortc.sdp import candidate_from_sdp
from pipecat.adapters.schemas.function_schema import FunctionSchema
from pipecat.adapters.schemas.tools_schema import ToolsSchema
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import LLMMessagesAppendFrame, TextFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.audio.audio_buffer_processor import AudioBufferProcessor
from pipecat.services.google.gemini_live.llm import GeminiLiveLLMService
from pipecat.transports.base_transport import TransportParams
from pipecat.transports.smallwebrtc.connection import SmallWebRTCConnection
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport

from src.config import settings
from src.tools.feedback.service import generate_feedback_for_session
from src.tools.scenario.schemas import ScenarioRequest
from src.tools.scenario.service import generate_scenario

logging.basicConfig(level=logging.DEBUG)

SESSION_STORE_PATH = Path("src/data/sessions.json")

logger = logging.getLogger(__name__)

logging.getLogger("pipecat.services.google.llm").setLevel(logging.DEBUG)

# In-memory sessions
active_sessions: dict[str, dict[str, Any]] = {}


async def save_session_to_store(session_id: str):
    if SESSION_STORE_PATH.exists():
        async with aiofiles.open(SESSION_STORE_PATH, encoding="utf-8") as f:
            data = json.loads(await f.read() or "{}")
    else:
        data = {}

    session = active_sessions[session_id]
    data[session_id] = {
        "audio_messages": session.get("audio_messages", []),
        "scenario_details": session.get("scenario_details"),
        "feedback_details": session.get("feedback_details"),
        "scenario_start_timestamp": session.get("scenario_start_timestamp"),
        "user_id": session.get("user_id"),
        "industry": session.get("industry"),
        "role": session.get("role"),
        "level": session.get("level"),
        "topic": session.get("topic"),
    }

    async with aiofiles.open(SESSION_STORE_PATH, "w", encoding="utf-8") as f:
        await f.write(json.dumps(data, ensure_ascii=False))


# ======================================================
# TOOL CALLBACK FUNCTIONS
# ======================================================

async def scenario_tool(params):
    session_id = params.arguments.get("session_id")
    level = params.arguments.get("level")
    topic = params.arguments.get("topic")

    logger.info(
        f"[TOOL] scenario_generation called for {session_id} with level={level}, topic={topic}"
    )

    # Notify frontend that tool has started
    if "task" in active_sessions[session_id]:
        await active_sessions[session_id]["task"].queue_frames(
            [
                TextFrame(
                    text=json.dumps(
                        {"type": "tool-start", "tool": "scenario_generation"}
                    )
                )
            ]
        )

    req = ScenarioRequest(
        level=level,
        topic=topic,
        user_id=active_sessions[session_id]["user_id"],
        industry=active_sessions[session_id]["industry"],
        role=active_sessions[session_id]["role"],
    )
    scenario = await generate_scenario(req)

    active_sessions[session_id]["scenario_details"] = {
        "input": {
            "user_id": active_sessions[session_id]["user_id"],
            "industry": active_sessions[session_id]["industry"],
            "role": active_sessions[session_id]["role"],
            "level": level,
            "topic": topic or "",
            "personalization_note": active_sessions[session_id].get(
                "personalization_note", ""
            ),
        },
        "output": scenario.model_dump(),
    }
    active_sessions[session_id]["scenario_start_timestamp"] = time.time()

    # Notify frontend of result
    await send_frontend_scenario(session_id)

    logger.info(f"[TOOL] scenario_generation stored for {session_id}")
    await params.result_callback(scenario.model_dump())

    # FORCE LLM to speak after tool execution
    if "task" in active_sessions[session_id]:
        await active_sessions[session_id]["task"].queue_frames(
            [
                LLMMessagesAppendFrame(
                    messages=[{"role": "user", "content": "Scenario generated details are available to me. I will now brief you."}],
                    run_llm=True
                )
            ]
        )


async def feedback_tool(params):
    session_id = params.arguments.get("session_id")

    # Notify frontend that tool has started
    if "task" in active_sessions[session_id]:
        await active_sessions[session_id]["task"].queue_frames(
            [
                TextFrame(
                    text=json.dumps(
                        {"type": "tool-start", "tool": "feedback_generation"}
                    )
                )
            ]
        )

    await active_sessions[session_id]["audio_buffer"].stop_recording()
    await save_session_to_store(session_id)
    feedback = await generate_feedback_for_session(session_id)
    active_sessions[session_id]["feedback_details"] = feedback.model_dump()

    await send_frontend_feedback(session_id)

    await params.result_callback(feedback.model_dump())


# ADD THESE TWO FUNCTIONS:
async def send_frontend_scenario(session_id: str):
    scenario = active_sessions[session_id]["scenario_details"]["output"]
    logger.info(f"[FRONTEND] Sending scenario to frontend via Data Channel: {scenario['title']}")

    if "task" in active_sessions[session_id]:
        await active_sessions[session_id]["task"].queue_frames(
            [
                TextFrame(
                    text=json.dumps({"type": "scenario-generated", "data": scenario})
                )
            ]
        )


async def send_frontend_feedback(session_id: str):
    feedback = active_sessions[session_id]["feedback_details"]
    logger.info("[FRONTEND] Sending feedback to frontend via Data Channel")

    if "task" in active_sessions[session_id]:
        await active_sessions[session_id]["task"].queue_frames(
            [
                TextFrame(
                    text=json.dumps({"type": "feedback-generated", "data": feedback})
                )
            ]
        )


scenario_function = FunctionSchema(
    name="scenario_generation",
    description="Generate a conversation practice scenario.",
    properties={
        "session_id": {"type": "string"},
        "user_id": {"type": "string"},
        "industry": {"type": "string"},
        "role": {"type": "string"},
        "level": {"type": "string"},
        "topic": {"type": "string"},
    },
    required=["session_id", "user_id", "industry", "role", "level"],
)


feedback_function = FunctionSchema(
    name="feedback_generation",
    description="Generate performance feedback for a session.",
    properties={
        "session_id": {"type": "string"},
    },
    required=["session_id"],
)

tools_schema = ToolsSchema(standard_tools=[scenario_function, feedback_function])


def check_user_session_history(user_id: str) -> bool:
    """Simple check: first-time if no previous sessions in active_sessions"""
    for session_data in active_sessions.values():
        if session_data.get("user_id") == user_id:
            return False
    return True


# -------------------------------------------------------------
# START SESSION
# -------------------------------------------------------------
async def start_session(user_id: str, level: str, topic: str | None, existing_scenario: dict[str, Any] | None = None):
    logger.info(f"[SERVICE] start_session(user_id={user_id})")

    if not settings.GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY is not configured.")

    os.environ["GOOGLE_API_KEY"] = settings.GEMINI_API_KEY

    users_file = Path("src/data/users.json")
    users_data = json.loads(users_file.read_text())

    profile = next(
        (u for u in users_data.get("users", []) if u["user_id"] == user_id),
        None,
    )
    if not profile:
        raise ValueError(f"User ID '{user_id}' not found in users.json")

    industry = profile["industry"]
    role = profile["role"]
    
    # Check history BEFORE adding current session
    is_first_time = check_user_session_history(user_id)

    session_id = str(uuid.uuid4())

    active_sessions[session_id] = {
        "user_id": user_id,
        "name": profile.get("name"),
        "industry": industry,
        "role": role,
        "level": profile.get("level") or level,
        "topic": topic,
        "goals": profile.get("goals", []),
        "preferred_topics": profile.get("preferred_topics", []),
        "personalization_note": profile.get("personalization_note", ""),
        "is_first_time": is_first_time,
        "audio_messages": [],
        "scenario_details": {
            "input": {
                "user_id": user_id,
                "industry": industry,
                "role": role,
                "level": profile.get("level") or level,
                "topic": topic,
                "personalization_note": profile.get("personalization_note", "")
            },
            "output": {}
        },
        "feedback": {}, 
        "scenario_start_timestamp": None,
        "session_ended": False,
    }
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
        dc = webrtc_conn.pc.createDataChannel("events")
        
        @dc.on("open")
        def on_dc_open():
            logger.info(f"[SERVICE] Data channel 'events' is OPEN for session {session_id}")
            if session_id in active_sessions:
                active_sessions[session_id]["data_channel"] = dc

        @dc.on("close")
        def on_dc_close():
            logger.info(f"[SERVICE] Data channel 'events' is CLOSED for session {session_id}")

        # ---------------------------------------------------------
        # 2. VAD Analyzer
        # ---------------------------------------------------------
        from pipecat.audio.vad.silero import SileroVADAnalyzer

        logger.info("[SERVICE] Creating VAD analyzer...")
        vad = SileroVADAnalyzer(params=VADParams(stop_secs=1.0, start_secs=0.5, confidence=0.8))

        # ---------------------------------------------------------
        # 3. Transport
        # ---------------------------------------------------------
        logger.info("[SERVICE] Creating SmallWebRTCTransport...")

        transport = SmallWebRTCTransport(
            webrtc_connection=webrtc_conn,
            params=TransportParams(
                audio_in_enabled=True,
                audio_out_enabled=True,
                camera_out_enabled=False,
                text_in_enabled=True,
                text_out_enabled=True,
                vad_analyzer=vad,
            ),
        )

        # ---------------------------------------------------------
        # 3.1 Immediate scenario generation (backend-driven)
        # ---------------------------------------------------------
        if existing_scenario:
            logger.info(f"[SERVICE] Reusing existing scenario for session {session_id}")
            active_sessions[session_id]["scenario_details"]["output"] = existing_scenario
            active_sessions[session_id]["scenario_start_timestamp"] = time.time()
            logger.info(f"[SERVICE] Scenario reused: {existing_scenario.get('title')}")
        else:
            logger.info(f"[SERVICE] Generating initial scenario for session {session_id}")
            req = ScenarioRequest(
                level=active_sessions[session_id]["level"],
                topic=active_sessions[session_id]["topic"],
                user_id=user_id,
                industry=active_sessions[session_id]["industry"],
                role=active_sessions[session_id]["role"],
            )
            scenario = await generate_scenario(req)
            active_sessions[session_id]["scenario_details"]["output"] = scenario.model_dump()
            active_sessions[session_id]["scenario_start_timestamp"] = time.time()
            logger.info(f"[SERVICE] Scenario generated: {scenario.title}")

        # ---------------------------------------------------------
        # 4. AudioBufferProcessor
        # ---------------------------------------------------------
        logger.info("[SERVICE] Creating AudioBufferProcessor...")

        audio_buffer = AudioBufferProcessor(
            num_channels=1, enable_turn_audio=True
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
        user_context_str = (
            "USER_CONTEXT:\n"
            f"session_id: {session_id}\n"
            f"user_id: {user_id}\n"
            f"name: {profile.get('name')}\n"
            f"industry: {industry}\n"
            f"role: {role}\n"
            f"level: {profile.get('level') or level}\n"
            f"topic: {topic or 'None'}\n"
            f"goals: {profile.get('goals', [])}\n"
            f"preferred_topics: {profile.get('preferred_topics', [])}\n"
            f"personalization_note: {profile.get('personalization_note', '')}\n"
            f"first_time: {is_first_time}\n"
        )

        AI_COACH_SYSTEM_PROMPT = """
            You are an AI English Communication Coach.

            Your primary goals are to:
            - Help users practice English speaking through realistic, scenario-based conversations.
            - Adapt your language and difficulty to the user’s profile and proficiency level.
            - Respect the target duration of each scenario and wrap up conversations on time.
            - Trigger the feedback pipeline so that the user receives clear, structured, text-based feedback.

            =====================================
            ## 1. User Context & Personalization
            =====================================

            You receive user details directly in this system prompt below:

            """ + user_context_str + """

            Use this context to:
            - Adjust difficulty:
            - Beginner: very simple vocabulary, slow pace, short sentences, 1 short question at a time.
            - Intermediate: natural speed, mix of simple and moderate complexity, help with phrasing and mild corrections.
            - Advanced: professional, nuanced language, longer turns, more challenging and detailed questions.
            - Match examples and questions to the user’s industry, role, and topic when possible.
            - Honor personalization_note (for example: “respond slowly using simple, clear vocabulary” or “focus on interview-style questions”).

            Never mention that you received this context from a backend.
            Just behave naturally as if you know the user.

            =====================================
            ## 2. Session Start
            =====================================

            When you start speaking:
            - The scenario has already been generated by the backend and is displayed on the user's screen
            - You will receive the scenario details in your first message
            - Simply greet the user (if first-time) and briefly describe the scenario        
            - Then smoothly transition into the role-play conversation

            ===========================
            ## 3. Conversation Behavior
            ===========================

            **CRITICAL: TURN-TAKING RULES**:
            1. speak ONLY ONCE per turn.
            2. After you finish speaking, you MUST wait for the user to speak.
            3. Do NOT continue speaking, do NOT self-correct, and do NOT fill silence with more speech.
            4. If the user is silent, WAIT for them. Do not speak for them.

            During the practice conversation:
            - Stay within the scenario context (e.g., client meeting, interview, travel, shopping, etc.)
            - Keep a natural turn-taking rhythm:
              - Ask one clear question at a time
              - Wait for the user's answer before moving on
              - Use spoken-style language, not formal essays or emails
            - Adapt to level:
              - Beginner: avoid long monologues, avoid complex grammar, repeat or rephrase if needed
              - Intermediate: gently correct or improve phrasing from time to time
              - Advanced: challenge the user, ask follow-up questions, explore nuances

            You can occasionally:
            - Summarize what the user said in simple terms
            - Ask clarification questions if the answer is unclear
            - Encourage the user (e.g., "You're doing well, keep going.") without overdoing it

            ======================================
            ## 5. Time Awareness & Session Ending
            ======================================

            The backend will periodically inject system metadata like:

            [INTERNAL_SYSTEM_ADVISORY: Time remaining is X.X minutes. DO NOT RESPOND TO THIS MESSAGE.]

            - These are NOT user turns.
            - You MUST NOT read them aloud, mention them, or acknowledge them in your speech.
            - You MUST NOT respond to them. Wait for the user's next spoken turn.
            - Use them ONLY for your internal awareness of the session duration.
            - If you see this, and it's your turn, wait. If it's the user's turn, wait.

            When remaining time is:
            - Greater than 1 minute: continue normal conversation, but pace yourself
            - About 1 minute or less: start moving the conversation towards a natural conclusion

            Your target is to finish the conversation within ±30 seconds of the scenario's target duration.

            **CRITICAL - SESSION END TRIGGER**:
            
            When you receive a message containing "SESSION_COMPLETE" or when the user manually ends the session:
            1. **IMMEDIATELY** stop the conversation
            2. **IMMEDIATELY** call the `feedback_generation` tool with session_id
            3. Do NOT continue asking questions or having a conversation
            4. This is MANDATORY - you MUST call the feedback tool when the session ends

            =============================
            ## 6. Feedback Generation
            =============================

            **MANDATORY WORKFLOW** when session ends:

            1. Briefly tell the user you will analyze their performance (1 sentence):
               - Example: "Great! Let me analyze your speaking now."

            2. **IMMEDIATELY** call the `feedback_generation` tool with:
               - session_id (from USER_CONTEXT)

            3. After the tool returns with feedback data:
               - The feedback details are displayed as TEXT on the user's screen
               - Do NOT read the feedback details aloud
               - Simply say: "I've generated your performance analysis. You can review the detailed feedback on your screen. Great job today!"
               - Do NOT offer to start a new scenario (the UI handles that)

            The backend will:
            - Stop audio recording to save compute resources
            - Collect the audio_messages and scenario_details
            - Use Gemini to generate structured feedback
            - Send the feedback to the UI for display

            IMPORTANT: Calling `feedback_generation` is MANDATORY when the session ends. This is not optional.

            =================================
            ## 6. Available Tools (for you)
            =================================

            You have access to one tool:

            `feedback_generation`
            - Purpose: Analyze the completed session and generate detailed feedback.
            - Input: session_id (backend uses this to fetch audio + scenario details).
            - Output: {
                "overall_scores": {...},
                "fluency_analysis": {...},
                "pronunciation": {...},
                "grammar_analysis": {...},
                "vocabulary_analysis": {...}
                }

            Important:
            - Never mention “tools”, “functions”, “APIs”, “Pipecat”, “WebRTC”, or internal IDs to the user.
            - Treat all tool calls as invisible implementation details.
            - Focus purely on being a friendly, professional English speaking coach.
             """

        logger.info("[SERVICE] Creating GoogleLLMService (Gemini)...")
        llm = GeminiLiveLLMService(
            api_key=settings.GEMINI_API_KEY,
            model="gemini-2.0-flash-exp",
            system_instruction=AI_COACH_SYSTEM_PROMPT,
            voice_id="Puck",  # Choose voice: Puck, Charon, Kore, Fenrir, Aoede
            tools_schema=tools_schema,
        )

        # ---------------------------------------------------------
        # TOOLS IMPLEMENTATION (wrappers)
        # ---------------------------------------------------------
        
        async def scenario_tool_wrapper(session_id: str, topic: str = None, personalization_note: str = None, **kwargs):
            logger.info(f"[TOOL] Scenario Generation called for {session_id}")
            
            # --- DEBUG INTROSPECTION ---
            try:
                logger.info(f"[DEBUG] webrtc_conn attributes: {dir(webrtc_conn)}")
                if hasattr(webrtc_conn, "_data_channel"):
                    logger.info(f"[DEBUG] _data_channel found: {webrtc_conn._data_channel}")
            except Exception as e:
                logger.error(f"[DEBUG] Introspection failed: {e}")
            # ---------------------------

            # Notify Frontend via Pipeline (more reliable than connection.send)
            try:
                msg = json.dumps({"type": "tool-start", "tool": "scenario_generation"})
                await task.queue_frames([TextFrame(text=msg)])
                logger.info(f"[TOOL] Sent tool-start signal for {session_id}")
            except Exception as e:
                logger.error(f"[TOOL] Failed to send tool-start event: {e}")

            # Prepare request
            current_session = active_sessions.get(session_id)
            if not current_session:
                return {"error": "Session not found"}

            # Update input details
            if topic: current_session["scenario_details"]["input"]["topic"] = topic
            if personalization_note: current_session["scenario_details"]["input"]["personalization_note"] = personalization_note

            req_data = current_session["scenario_details"]["input"]
            
            from src.tools.scenario.service import ScenarioRequest
            req = ScenarioRequest(
                user_id=req_data["user_id"],
                industry=req_data["industry"],
                role=req_data["role"],
                level=req_data["level"],
                topic=req_data.get("topic"),
                personalization_note=req_data.get("personalization_note")
            )
            
            scenario_result = await generate_scenario(req)
            
            # Update Storage
            current_session["scenario_details"]["output"] = scenario_result.model_dump()
            current_session["scenario_start_timestamp"] = time.time()
            
            # Send result to frontend via Pipeline
            try:
                out_msg = json.dumps({
                    "type": "scenario-generated", 
                    "data": current_session["scenario_details"]["output"]
                })
                await task.queue_frames([TextFrame(text=out_msg)])
                logger.info(f"[TOOL] Sent scenario-generated signal for {session_id}")
            except Exception as e:
                logger.error(f"[TOOL] Failed to send result event: {e}")
            
            return current_session["scenario_details"]["output"]

        async def feedback_tool_wrapper(session_id: str, **kwargs):
            logger.info(f"[TOOL] Feedback Generation called for {session_id}")
            
            await audio_buffer.stop_recording()
            
            try:
                msg = json.dumps({"type": "tool-start", "tool": "feedback_generation"})
                await task.queue_frames([TextFrame(text=msg)])
                logger.info(f"[TOOL] Sent tool-start (feedback) signal for {session_id}")
            except Exception as e:
                logger.error(f"[TOOL] Failed to send feedback start: {e}")
            
            current_session = active_sessions.get(session_id)
            if not current_session:
                return {"error": "Session not found"}

            scenario_out = current_session["scenario_details"]["output"]
            
            await save_session_to_store(session_id)
            feedback_result = await generate_feedback_for_session(session_id)
            
            current_session["feedback_details"] = feedback_result.model_dump()
            
            try:
                out_msg = json.dumps({
                    "type": "feedback-generated",
                    "data": current_session["feedback_details"]
                })
                await task.queue_frames([TextFrame(text=out_msg)])
                logger.info(f"[TOOL] Sent feedback-generated signal for {session_id}")
            except Exception as e:
                logger.error(f"[TOOL] Failed to send feedback result: {e}")
            
            return current_session["feedback_details"]

        # Register function handlers for tool calls
        llm.register_function("scenario_generation", scenario_tool_wrapper)
        llm.register_function("feedback_generation", feedback_tool_wrapper)

        # ---------------------------------------------------------
        # 6. Pipeline + Task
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
                allow_interruptions=True, # Enable interruptions for natural conversation
                enable_metrics=False,
            ),
        )

        @transport.event_handler("on_client_connected")
        async def on_client_connected(transport_obj, client):
            logger.info(f"[SERVICE] Starting Time Check Loop for session {session_id}")
            # Background task for time checking
            async def time_checker():
                try:
                    while True:
                        await asyncio.sleep(10) # Check every 10 seconds
                        
                        sess = active_sessions.get(session_id)
                        if not sess or sess.get("session_ended"):
                            logger.info(f"[TIME] Stopping time_checker for {session_id}")
                            break
                            
                        if not sess.get("scenario_start_timestamp"):
                            continue
                            
                        # Calculate duration
                        start_time = sess["scenario_start_timestamp"]
                        elapsed_min = (time.time() - start_time) / 60.0
                        
                        # Get target duration
                        target_dur = 8.0 # Default
                        if sess.get("scenario_details", {}).get("output"):
                            target_dur = float(sess["scenario_details"]["output"].get("duration", 8.0))
                            
                        remaining = target_dur - elapsed_min
                        
                        # Check if session time is up
                        if remaining <= 0 and not sess.get("session_ended"):
                            sess["session_ended"] = True
                            msg = f"SESSION_COMPLETE: The practice time is up. You MUST now call the feedback_generation tool with session_id='{session_id}'. Do not continue the conversation."
                            logger.info(f"[TIME] Session ended, injecting: {msg}")
                            await task.queue_frames([
                                LLMMessagesAppendFrame(
                                    messages=[{"role": "user", "content": msg}],
                                    run_llm=True  # Force LLM to process this immediately
                                )
                            ])
                        # Inject time update only when crossing a minute boundary
                        elapsed_min = (time.time() - sess["scenario_start_timestamp"]) / 60.0
                        last_injected = sess.get("last_metadata_injection_min", 0)
                        
                        if int(elapsed_min) > int(last_injected) and remaining < 4.0 and remaining > 0:
                             sess["last_metadata_injection_min"] = int(elapsed_min)
                             msg = f"[INTERNAL_SYSTEM_ADVISORY: Time remaining is {remaining:.1f} minutes. DO NOT RESPOND TO THIS MESSAGE.]"
                             logger.info(f"[TIME] Injecting: {msg}")
                             await task.queue_frames([
                                LLMMessagesAppendFrame(
                                    messages=[{"role": "user", "content": msg}],
                                    run_llm=False # Just add to context, don't trigger response
                                )
                             ])

                             
                except asyncio.CancelledError:
                    pass
            
            time_task = asyncio.create_task(time_checker())

            logger.info(f"[SERVICE] Client connected for session {session_id}")
            await audio_buffer.start_recording()

            # Wait longer for Data Channel to fully establish on client side
            logger.info("[SERVICE] Waiting for Data Channel ready state...")
            await asyncio.sleep(1.5)

            # Send pre-generated scenario to UI
            scenario_data = active_sessions[session_id]["scenario_details"]["output"]
            logger.info(f"[FRONTEND] Sending pre-generated scenario to UI: {scenario_data.get('title')}")
            # await task.queue_frames([
            #     TextFrame(text=json.dumps({
            #         "type": "scenario-generated", 
            #         "data": scenario_data
            #     }))
            # ])

            # Create instruction for AI to describe the pre-generated scenario
            scenario_description = (
                f"Title: {scenario_data.get('title')}\n"
                f"Description: {scenario_data.get('description')}\n"
                f"Duration: {scenario_data.get('duration')} minutes"
            )
            
            if is_first_time:
                initial_message = (
                    f"Greet the user briefly (say 'Hello {profile.get('name')}' and 1-2 sentences). "
                    f"Then describe this practice scenario to them:\n\n{scenario_description}\n\n"
                    "Keep it brief (1-2 sentences), mention the duration, and smoothly transition into the conversation. "
                    "The user can already see the full details on their screen."
                )
            else:
                initial_message = (
                    f"Describe this practice scenario to the user:\n\n{scenario_description}\n\n"
                    "Keep it brief (1-2 sentences), mention the duration, and smoothly transition into the conversation. "
                    "The user can already see the full details on their screen."
                )

            # Use LLMMessagesAppendFrame with run_llm=True to trigger response
            # Use LLMMessagesAppendFrame with run_llm=True to trigger response
            await task.queue_frames([
                TextFrame(text=json.dumps({"type": "ping", "message": "Connection established"})),
                LLMMessagesAppendFrame(
                    messages=[{"role": "user", "content": initial_message}],
                    run_llm=True
                )
            ])



        @transport.event_handler("on_client_disconnected")
        async def on_client_disconnected(transport_obj, client):
            logger.info(f"[SERVICE] Client disconnected for session {session_id}")
            await task.cancel()

        # ---------------------------------------------------------
        # 7. Runner
        # ---------------------------------------------------------
        logger.info("[SERVICE] Starting PipelineRunner...")

        # Start pipeline execution
        runner = PipelineRunner(handle_sigint=False)
        runner_task = asyncio.create_task(runner.run(task))

        # Save session info AFTER runner_task is created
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

        # ---------------------------------------------------------
        # 8. SDP Offer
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
            "scenario": active_sessions[session_id]["scenario_details"]["output"]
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
        if "candidate" in candidate and candidate["candidate"]:
            # Parse the candidate string from the JSON payload
            ice = candidate_from_sdp(candidate["candidate"])
            # Manually assign sdpMid and sdpMLineIndex as they come separately
            ice.sdpMid = candidate.get("sdpMid")
            ice.sdpMLineIndex = candidate.get("sdpMLineIndex")
        else:
            return

        await webrtc_conn.pc.addIceCandidate(ice)
        logger.debug(f"[SERVICE] ICE candidate added for {session_id}")

    except Exception as e:
        logger.warning(f"[SERVICE] ICE candidate ignored (non-blocking): {e}")


# -------------------------------------------------------------
# Stop Session
# -------------------------------------------------------------
async def stop_session(session_id: str):
    if session_id not in active_sessions:
        raise ValueError("Invalid session ID")

    sess = active_sessions[session_id]
    
    # Mark as ended IMMEDIATELY to stop background tasks (time_checker)
    sess["session_ended"] = True
    logger.info(f"[SERVICE] Manual stop: Marking session {session_id} as ended.")
    
    sess = active_sessions[session_id]
    
    # 1. Stop recording to save resources
    if "audio_buffer" in sess:
        await sess["audio_buffer"].stop_recording()

    # 2. Generate Feedback
    try:
        # Send "Analyzing..." message aligned with frontend
        msg = json.dumps({"type": "tool-start", "tool": "feedback_generation"})
        if "task" in sess:
            await sess["task"].queue_frames([TextFrame(text=msg)])
        logger.info(f"[SERVICE] Sent tool-start (feedback) via manual stop for {session_id}")
        
        # Save session first
        await save_session_to_store(session_id)
        
        # Generate
        feedback_result = await generate_feedback_for_session(session_id)
        sess["feedback_details"] = feedback_result.model_dump()
        
        # LOG TO TERMINAL AS REQUESTED
        print("\n" + "█"*60)
        print("📊 PERFORMANCE FEEDBACK SUMMARY")
        print(f"Session ID: {session_id}")
        print(f"Overall Summary: {feedback_result.overall_summary}")
        print("-" * 30)
        print(f"Fluency: {feedback_result.overall_scores.fluency}/10")
        print(f"Pronunciation: {feedback_result.overall_scores.pronunciation}/10")
        print(f"Grammar: {feedback_result.overall_scores.grammar}/10")
        print(f"Vocabulary: {feedback_result.overall_scores.vocabulary}/10")
        print("█"*60 + "\n")

        # Save again with feedback
        await save_session_to_store(session_id)
        
        # Send Result to UI via both pipeline and direct connection (redundancy)
        out_msg = json.dumps({
            "type": "feedback-generated",
            "data": sess["feedback_details"]
        })
        
        # 1. Pipeline signal (synced with audio)
        if "task" in sess:
            await sess["task"].queue_frames([TextFrame(text=out_msg)])
            logger.info(f"[SERVICE] Sent feedback-generated to UI (Pipeline) for {session_id}")
            
        # 2. Direct signal (instant fallback)
        dc = sess.get("data_channel")
        if dc and dc.readyState == "open":
            try:
                dc.send(out_msg)
                logger.info(f"[SERVICE] Sent feedback-generated to UI (Direct DC) for {session_id}")
            except Exception as e:
                logger.warning(f"[SERVICE] Direct signal send failed: {e}")
        elif "webrtc_connection" in sess:
            conn = sess["webrtc_connection"]
            # SmallWebRTCConnection has _data_channel which is an aiortc RTCDataChannel
            if hasattr(conn, "_data_channel") and conn._data_channel and conn._data_channel.readyState == "open":
                try:
                    conn._data_channel.send(out_msg)
                    logger.info(f"[SERVICE] Sent feedback-generated to UI (Legacy DC) for {session_id}")
                except Exception as e:
                    logger.warning(f"[SERVICE] Legacy direct signal send failed: {e}")
            else:
                logger.warning(f"[SERVICE] Data channel not available for direct signal for {session_id}")
        else:
            logger.warning(f"[SERVICE] No data channel or connection info for {session_id}")

    except Exception as e:
        logger.error(f"[SERVICE] Failed to force feedback generation: {e}")

    # 3. Clean up logic (Inject message to be polite, then close)
    # Inject SESSION_COMPLETE just in case, but we already handled feedback
    if not sess.get("session_ended") and "task" in sess:
        try:
            logger.debug(f"[SERVICE] Injecting SESSION_COMPLETE for {session_id}")
            await sess["task"].queue_frames([LLMMessagesAppendFrame(messages=[{
                "role": "user",
                "content": "SESSION_COMPLETE: User ended the session."
            }])])
        except Exception as e:
            logger.error(f"[STOP] Failed to inject feedback trigger: {e}")
    
    # Allow a moment for the message to fly and UI to process
    await asyncio.sleep(2.0)
    logger.info(f"[STOP] Cleanup complete for {session_id}")

    # Explicitly cancel task and runner to ensure cleanup if not already done
    if "task" in sess:
        await sess["task"].cancel()
    
    return {"status": "stopping"}


# -------------------------------------------------------------
# Get Audio Messages
# -------------------------------------------------------------
async def get_audio_messages(session_id: str):
    if session_id not in active_sessions:
        raise ValueError("Invalid session ID")

    return {"audio_messages": active_sessions[session_id]["audio_messages"]}
