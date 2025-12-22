
import asyncio
import json
import logging
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pipecat.frames.frames import TextFrame

# Import the service module (assuming it's in src.sessions.service)
# We need to patch the dependencies *before* importing or use patch.dict
# But since we are testing callbacks, we can import them and patch active_sessions.

from src.sessions.service import (
    active_sessions,
    scenario_tool,
    feedback_tool,
    send_frontend_scenario,
    send_frontend_feedback
)
from src.tools.scenario.schemas import ScenarioResponse, ScenarioRequest
from src.tools.feedback.schemas import FeedbackResponse, OverallScores, FluencyAnalysis, PronunciationAnalysis, GrammarAnalysis, VocabularyAnalysis

# Mock Data
MOCK_SESSION_ID = "test-session-123"
MOCK_USER_ID = "user_001"

@pytest.mark.asyncio
async def test_scenario_tool_flow():
    # Setup Mock Task
    mock_task = AsyncMock()
    mock_task.queue_frames = AsyncMock()
    
    # Setup Mock Session
    active_sessions[MOCK_SESSION_ID] = {
        "user_id": MOCK_USER_ID,
        "industry": "Tech",
        "role": "Dev",
        "task": mock_task,
        # checking if other fields are needed
        "personalization_note": "None"
    }
    
    # Mock params
    mock_params = MagicMock()
    mock_params.arguments = {"session_id": MOCK_SESSION_ID, "level": "beginner", "topic": "work"}
    mock_params.result_callback = AsyncMock()
    
    # Mock generate_scenario to return immediate result
    with patch("src.sessions.service.generate_scenario", new_callable=AsyncMock) as mock_gen:
        mock_gen.return_value = ScenarioResponse(
            title="Test Scenario",
            description="Test Description",
            duration=5
        )
        
        # ACT
        await scenario_tool(mock_params)
        
        # ASSERT 1: "tool-start" message sent
        # We expect queue_frames to be called multiple times.
        # First call should be tool-start
        calls = mock_task.queue_frames.call_args_list
        assert len(calls) >= 2
        
        args1, _ = calls[0]
        frame1 = args1[0][0] # First frame of first call
        assert isinstance(frame1, TextFrame)
        data1 = json.loads(frame1.text)
        assert data1["type"] == "tool-start"
        assert data1["tool"] == "scenario_generation"
        
        # ASSERT 2: generate_scenario called
        mock_gen.assert_called_once()
        
        # ASSERT 3: "scenario-generated" message sent
        args2, _ = calls[1]
        frame2 = args2[0][0]
        assert isinstance(frame2, TextFrame)
        data2 = json.loads(frame2.text)
        assert data2["type"] == "scenario-generated"
        assert data2["data"]["title"] == "Test Scenario"
        
        # ASSERT 4: internal state updated
        assert active_sessions[MOCK_SESSION_ID]["scenario_details"]["output"]["title"] == "Test Scenario"


@pytest.mark.asyncio
async def test_feedback_tool_flow():
    # Setup Mock Task & AudioBuffer
    mock_task = AsyncMock()
    mock_task.queue_frames = AsyncMock()
    
    mock_audio = AsyncMock()
    mock_audio.stop_recording = AsyncMock()
    
    # Setup Mock Session
    active_sessions[MOCK_SESSION_ID] = {
        "user_id": MOCK_USER_ID,
        "task": mock_task,
        "audio_buffer": mock_audio,
        "audio_messages": [], # needed for save_session
        "industry": "Tech",
        "role": "Dev",
        "level": "Beginner",
        "topic": "Test"
    }

    # Mock params
    mock_params = MagicMock()
    mock_params.arguments = {"session_id": MOCK_SESSION_ID}
    mock_params.result_callback = AsyncMock()
    
    # Mock dependent functions
    with patch("src.sessions.service.save_session_to_store", new_callable=AsyncMock) as mock_save, \
         patch("src.sessions.service.generate_feedback_for_session", new_callable=AsyncMock) as mock_gen_feedback:
        
        mock_gen_feedback.return_value = FeedbackResponse(
                overall_scores=OverallScores(fluency=8.0, pronunciation=7.0, grammar=8.0, vocabulary=7.5),
                fluency_analysis=FluencyAnalysis(comment="Good"),
                pronunciation=PronunciationAnalysis(comment="Clear"),
                grammar_analysis=GrammarAnalysis(comment="Correct"),
                vocabulary_analysis=VocabularyAnalysis(comment="Varied"),
                overall_summary="Nice job"
            )

        # ACT
        await feedback_tool(mock_params)
        
        # ASSERT 1: "tool-start" message sent
        calls = mock_task.queue_frames.call_args_list
        assert len(calls) >= 2
        
        args1, _ = calls[0]
        data1 = json.loads(args1[0][0].text)
        assert data1["type"] == "tool-start"
        assert data1["tool"] == "feedback_generation"
        
        # ASSERT 2: stop_recording called
        mock_audio.stop_recording.assert_called_once()
        
        # ASSERT 3: "feedback-generated" message sent
        args2, _ = calls[1]
        data2 = json.loads(args2[0][0].text)
        assert data2["type"] == "feedback-generated"
        assert data2["data"]["overall_scores"]["fluency"] == 8.0

