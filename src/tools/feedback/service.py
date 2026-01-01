import base64
import json
import logging
import os
from typing import Any

import aiofiles
import google.generativeai as genai
from dotenv import load_dotenv

from .schemas import (
    FeedbackResponse,
    FluencyAnalysis,
    GrammarAnalysis,
    OverallScores,
    PronunciationAnalysis,
    VocabularyAnalysis,
)

# ------------------------ SETUP ------------------------

load_dotenv()

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s: %(message)s")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
MODEL_NAME = "gemini-2.0-flash-exp"
SESSION_STORE = os.getenv("SESSION_STORE_PATH", "src/data/sessions.json")

# Usage of integer 1 for the 'balanced mode' thinking budget,
# as defined in Speech Analysis POC script.
BALANCED_THINKING_BUDGET_TOKENS = 1

if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)


def _add_wav_header(pcm_data: bytes, sample_rate: int = 16000) -> bytes:
    """Wrap raw PCM data in a WAV container."""
    import struct

    num_channels = 1
    sample_width = 2  # 16-bit
    num_samples = len(pcm_data) // (num_channels * sample_width)

    # Standard WAV header (44 bytes)
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + len(pcm_data),
        b"WAVE",
        b"fmt ",
        16,
        1,  # PCM
        num_channels,
        sample_rate,
        sample_rate * num_channels * sample_width,
        num_channels * sample_width,
        sample_width * 8,
        b"data",
        len(pcm_data),
    )
    return header + pcm_data


# ------------------------ SESSION LOADER ------------------------

async def _load_session(session_id: str) -> dict[str, Any] | None:
    """Load sessions asynchronously from JSON file."""
    if not os.path.exists(SESSION_STORE):
        return None

    async with aiofiles.open(SESSION_STORE, encoding="utf-8") as fh:
        content = await fh.read()
        data = json.loads(content)

    return data.get(session_id)


# ------------------------ BUILD GEMINI MESSAGES ------------------------

def _build_messages(session: dict[str, Any]) -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = []

    scenario_details = session.get("scenario_details", {})
    scenario_input = scenario_details.get("input", {})
    scenario_output = scenario_details.get("output", {})

    # SYSTEM INSTRUCTION
    system_prompt = (
        "You are an expert AI Communication Coach. Your task is to analyze a recorded English speaking practice session "
        "and provide highly detailed, structured feedback.\n\n"
        "### Context:\n"
        f"- Scenario Title: {scenario_output.get('title', 'Unknown')}\n"
        f"- Target Goals: {scenario_input.get('goals', 'Improve communication')}\n"
        f"- User Level: {scenario_input.get('level', 'beginner')}\n\n"
        "### Instructions:\n"
        "Analyze the provided audio messages for:\n"
        "1. **Fluency**: Evaluate speech length, speaking rate (words per minute), and identify specific pause fillers (e.g., 'uh', 'um') and the count of long pauses.\n"
        "2. **Pronunciation**: Identify specific words that were mispronounced and provide an accuracy score (0-100) for each based on the user's level.\n"
        "3. **Grammar**: List clear grammatical errors and provide the corrected version for each.\n"
        "4. **Vocabulary**: Identify words used and suggest better, more sophisticated, or industry-appropriate alternatives.\n"
        "5. **Overall Scores**: Provide a 0.0 to 10.0 score for each category.\n\n"
        "Return the analysis EXCLUSIVELY as a JSON object matching this structure:\n"
        "{\n"
        '  "overall_scores": {"fluency": float, "pronunciation": float, "grammar": float, "vocabulary": float},\n'
        '  "fluency_analysis": {"speech_length": "string", "speaking_rate": "string", "pause_fillers": ["str"], "long_pauses": int},\n'
        '  "pronunciation": {"mispronounced_words": [{"word": "string", "accuracy_score": float}]},\n'
        '  "grammar_analysis": {"errors": [{"error": "string", "correction": "string"}]},\n'
        '  "vocabulary_analysis": {"suggestions": [{"word": "string", "better_alternative": "string"}]},\n'
        '  "overall_summary": "detailed multi-sentence paragraph"\n'
        "}"
    )

    messages.append({"role": "system", "content": system_prompt})

    # INLINE AUDIO MESSAGES
    for msg in session.get("audio_messages", []):
        base64_audio = msg.get("audio")
        if not base64_audio:
            continue

        # Map role 'assistant' to 'model' for Gemini API
        role = msg.get("role", "user")
        if role == "assistant":
            role = "model"

        # Prepare audio with WAV header
        wav_audio = _add_wav_header(base64.b64decode(base64_audio))

        messages.append(
            {
                "role": role,
                "parts": [
                    {
                        "inline_data": {
                            "mime_type": "audio/wav",
                            "data": base64.b64encode(wav_audio).decode(),
                        }
                    }
                ],
            }
        )

    # FINAL USER REQUEST
    messages.append(
        {
            "role": "user",
            "content": (
                "Based on the conversation above and the scenario context, generate the detailed feedback JSON object now. "
                "Ensure scores are realistic and suggestions are constructive."
            ),
        }
    )

    return messages


# ------------------------ PARSE GEMINI JSON ------------------------


def _extract_json(raw: str) -> dict:
    clean = raw.replace("```json", "").replace("```", "").strip()
    start = clean.find("{")
    end = clean.rfind("}") + 1

    if start == -1 or end <= 0:
        raise ValueError("Could not extract JSON from model output")

    return json.loads(clean[start:end])


# ------------------------ FALLBACK LOGIC ------------------------


async def _fallback_feedback(session: dict[str, Any]) -> FeedbackResponse:
    """Deterministic fallback used when Gemini fails or API key is missing."""

    user_msgs = [
        m for m in session.get("audio_messages", []) if m.get("role") == "user"
    ]

    # Simple heuristic scoring
    count = len(user_msgs)
    flu = min(10.0, 6.0 + 0.5 * count)

    overall = OverallScores(
        fluency=round(flu, 1),
        pronunciation=6.0,
        grammar=6.0,
        vocabulary=6.0,
    )

    return FeedbackResponse(
        overall_scores=overall,
        fluency_analysis=FluencyAnalysis(),
        pronunciation=PronunciationAnalysis(),
        grammar_analysis=GrammarAnalysis(),
        vocabulary_analysis=VocabularyAnalysis(),
        overall_summary="Fallback feedback. Enable Gemini for full analysis.",
    )

# ------------------------ MAIN SERVICE FUNCTION ------------------------

async def generate_feedback_for_session(
    session_id: str,
    thinking_budget_tokens: int | None = None,  # Renamed parameter for clarity
) -> FeedbackResponse:
    """
    Main entry point:
    - load session
    - build messages
    - call Gemini
    - parse response
    - return FeedbackResponse
    """

    session = await _load_session(session_id)
    if not session:
        raise FileNotFoundError(f"Session '{session_id}' not found at {SESSION_STORE}")

    messages = _build_messages(session)

    # Determine the final thinking budget using the balanced default as a fallback
    final_budget = thinking_budget_tokens or BALANCED_THINKING_BUDGET_TOKENS

    # If no Gemini key, use fallback
    if not GEMINI_API_KEY:
        logger.warning("GEMINI_API_KEY missing → Using fallback feedback.")
        return await _fallback_feedback(session)
    
    formatted_contents = []
    
    system_instruction = None
    
    for m in messages:
        role = m.get("role")
        content_data = m.get("content")
        parts_data = m.get("parts")
        
        if role == "system":
            system_instruction = content_data
            continue
            
        parts = []
        if parts_data:
            parts = parts_data
        elif isinstance(content_data, list):
            parts = content_data
        elif isinstance(content_data, str):
            parts = [{"text": content_data}]
            
        formatted_contents.append({
            "role": role,
            "parts": parts
        })

    try:
        logger.info(f"[FEEDBACK] Calling Gemini for session {session_id}...")
        
        generation_config = {
            "temperature": 0.0,
            "response_mime_type": "application/json"
        }

        model = genai.GenerativeModel(
            MODEL_NAME,
            system_instruction=system_instruction
        )

        response = model.generate_content(
            contents=formatted_contents, 
            generation_config=generation_config
        )

        raw = ""
        if hasattr(response, "candidates") and response.candidates:
            candidate = response.candidates[0]
            if candidate.finish_reason.name == "SAFETY":
                raise ValueError("Safety block")

            if hasattr(candidate, "content") and candidate.content.parts:
                for part in candidate.content.parts:
                    if hasattr(part, "text"):
                        raw += part.text

        elif hasattr(response, "text"):
            raw = response.text.strip()

        if not raw:
            raise ValueError("Empty Gemini response")
        
        logger.info(f"[FEEDBACK] Gemini response received for {session_id}")

        json_data = _extract_json(raw)
        return FeedbackResponse.parse_obj(json_data)

    except Exception as exc:
        logger.warning(f"Gemini failed → fallback used. Reason: {exc}")
        return await _fallback_feedback(session)
