import json
import logging
import os

import google.generativeai as genai
from dotenv import load_dotenv

from .schemas import ScenarioRequest, ScenarioResponse

# Load environment variables
load_dotenv()

# Logger setup
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s: %(message)s")

# Configure Gemini
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
model = genai.GenerativeModel(
    "gemini-2.0-flash-exp",
    generation_config={
        "temperature": 0.8,
        "max_output_tokens": 512,
    },
)


async def generate_scenario(request: ScenarioRequest) -> ScenarioResponse:
    """
    Generate a communication scenario using Gemini.
    This is a clean service layer function (no Pipecat).
    """

    industry = request.industry
    role = request.role
    level = request.level
    topic = request.topic or "general conversation"
    personalization_note = request.personalization_note or "none"

    # ---------- PROMPT ----------
    prompt = (
        "You are an AI Communication Coach.\n\n"
        "Create a creative, realistic, and HIGHLY SPECIFIC JSON object describing an English communication scenario "
        "for a user with:\n"
        f"- Industry: {industry}\n"
        f"- Role: {role}\n"
        f"- English Level: {level}\n"
        f"- Topic: {topic}\n"
        f"- Personalization Note: {personalization_note}\n\n"
        "CRITICAL: Avoid common clichés (like 'meeting a new classmate' or 'ordering coffee') unless specifically requested. "
        "Be inventive! Think of professional challenges, specific industry problems, or unique social situations "
        "relevant to the user's role and profile.\n\n"
        "Respond ONLY with a valid JSON object using markdown ```json.\n\n"
        "{\n"
        '  "title": "short scenario title",\n'
        '  "description": "two-line explanation of the scenario and the '
        '   communication goal",\n'
        '  "duration": integer (minutes)\n'
        "}"
    )

    logger.info(f"Scenario generation prompt: {prompt}")

    try:
        response = model.generate_content(prompt)

        content = ""

        # Extract content robustly
        if response.candidates:
            candidate = response.candidates[0]

            # Safety check
            if candidate.finish_reason.name == "SAFETY":
                raise ValueError("Gemini blocked output due to safety.")

            if candidate.content and candidate.content.parts:
                for part in candidate.content.parts:
                    if hasattr(part, "text"):
                        content += part.text
        elif hasattr(response, "text") and response.text:
            content = response.text.strip()

        if not content:
            raise ValueError(
                "Empty Gemini response. Finish reason: "(
                    response.candidates[0].finish_reason.name
                    if response.candidates
                    else "UNKNOWN"
                )
            )

        # -------- CLEAN JSON BLOCK --------
        clean_content = content.replace("```json", "").replace("```", "").strip()

        json_start = clean_content.find("{")
        json_end = clean_content.rfind("}") + 1

        if json_start == -1 or json_end == 0:
            raise json.JSONDecodeError(
                "Could not find valid JSON structure in response.",
                clean_content,
                0,
            )

        final_json = clean_content[json_start:json_end]

        scenario_dict = json.loads(final_json)

        return ScenarioResponse(**scenario_dict)

    except Exception as e:
        logger.warning(
            f"⚠️ Gemini scenario generation failed — using fallback. Reason: {e}"
        )

        # -------- FALLBACK --------
        fallback_description = (
            f"Practice {topic} communication as a {role} in the {industry} field. "
            f"This session helps improve clarity, confidence, and fluency "
            f"{personalization_note if personalization_note != 'none' else ''}."
        ).strip()

        duration_by_level = {"beginner": 5, "intermediate": 10, "advanced": 15}

        scenario_dict = {
            "title": f"{level.capitalize()} {industry} Communication Practice",
            "description": fallback_description,
            "duration": duration_by_level.get(level, 10),
        }

        return ScenarioResponse(**scenario_dict)
