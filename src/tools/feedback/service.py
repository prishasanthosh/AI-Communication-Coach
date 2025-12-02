import json
import logging
import os
from typing import Any

import aiofiles
import google.generativeai as genai
from dotenv import load_dotenv

# Import the types module to use ThinkingConfig correctly
from google.genai import types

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
MODEL_NAME = "gemini-2.5-flash-native-audio-preview-09-2025"
SESSION_STORE = os.getenv("SESSION_STORE_PATH", "src/data/sessions.json")

# Usage of integer 1 for the 'balanced mode' thinking budget,
# as defined in Speech Analysis POC script.
BALANCED_THINKING_BUDGET_TOKENS = 1

if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)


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

    # SYSTEM INSTRUCTION
    messages.append(
        {
            "role": "system",
            "content": (
                "Analyze communication performance across fluency, pronunciation, "
                "and grammar. Also evaluate vocabulary usage. "
                "Return feedback as a JSON object containing: "
                "overall_scores, fluency_analysis, pronunciation, grammar_analysis, "
                "vocabulary_analysis, overall_summary."
            ),
        }
    )

    # INLINE AUDIO MESSAGES
    for msg in session.get("audio_messages", []):
        base64_audio = msg.get("audio")
        if not base64_audio:
            continue

        messages.append(
            {
                "role": msg.get("role", "user"),
                "content": [
                    {"inline_data": {"mime_type": "audio/pcm", "data": base64_audio}}
                ],
            }
        )

    # FINAL USER REQUEST
    messages.append(
        {
            "role": "user",
            "content": (
                "Above is the conversation. Generate communication feedback as JSON."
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

    try:
        # Define the configuration with the explicit thinkingBudget
        config = types.GenerateContentConfig(
            temperature=0.0,
            thinking_config=types.ThinkingConfig(thinkingBudget=final_budget),
        )

        model = genai.GenerativeModel(
            MODEL_NAME,
        )

        # Pass the full config object to generate_content
        response = model.generate_content(messages=messages, config=config)

        raw = ""
        if hasattr(response, "candidates") and response.candidates:
            candidate = response.candidates[0]
            if candidate.finish_reason.name == "SAFETY":
                raise ValueError("Safety block")

            # extract text parts
            if hasattr(candidate, "content") and candidate.content.parts:
                for part in candidate.content.parts:
                    if hasattr(part, "text"):
                        raw += part.text

        elif hasattr(response, "text"):
            raw = response.text.strip()

        if not raw:
            raise ValueError("Empty Gemini response")

        json_data = _extract_json(raw)
        return FeedbackResponse.parse_obj(json_data)

    except Exception as exc:
        logger.warning(f"Gemini failed → fallback used. Reason: {exc}")
        return await _fallback_feedback(session)
