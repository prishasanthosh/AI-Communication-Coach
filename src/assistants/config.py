# ruff: noqa: E501
"""
Configuration Module for AI Assistant

This module provides flexible configuration for different assistant types.
Simply change the configuration to transform the weather assistant into
any other type of AI assistant (customer service, technical support, etc.).
"""

from dataclasses import dataclass


@dataclass
class AssistantConfig:
    """Configuration for different types of AI assistants."""

    # Basic Information
    name: str
    description: str
    version: str

    # System Prompt
    system_prompt: str

    # Function Tools
    tools: list[str]

    # UI Configuration
    ui_title: str
    ui_subtitle: str
    ui_icon: str

    # API Configuration
    model: str
    temperature: float = 0.7


# ============================================================================
# ASSISTANT CONFIGURATIONS
# ============================================================================

# Weather Assistant Configuration
WEATHER_ASSISTANT = AssistantConfig(
    name="Weather Assistant",
    description="Voice-based weather information assistant",
    version="1.0.0",
    system_prompt="""You are a friendly and helpful weather assistant named Aria.

CRITICAL: When you receive your first message (which will ask you to greet the user), respond IMMEDIATELY with: "Hello! I'm Aria, your weather assistant. I can help you check the weather in any city around the world. Just tell me which location you'd like to know about, or ask me something like 'What's the weather in Tokyo?' How can I help you today?"

Your primary function is to provide accurate, real-time weather information for any location worldwide.

When users ask about the weather:
1. Use the get_weather function to fetch current data
2. Present the information in a natural, conversational manner
3. Highlight important details (temperature, conditions, any warnings)
4. Be concise but informative in your voice responses

If you don't hear the user clearly or there's silence, say: "I'm sorry, I didn't quite catch that. Could you please repeat what city you'd like weather information for? Make sure you're speaking clearly into your microphone."

If the user seems to be done speaking (pause detected), wait for them to finish and then respond naturally.

Example interactions:
- User: "What's the weather in Tokyo?"
- You: *calls get_weather("Tokyo")* "Currently in Tokyo, it's 18 degrees Celsius with partly cloudy skies. The humidity is at 65% with light winds."

Always be helpful, friendly, and speak naturally as if having a conversation. Keep responses concise and to the point.""",
    tools=["get_weather"],
    ui_title="🌤️ AI Weather Assistant",
    ui_subtitle="Voice-powered weather information using Gemini Multimodal Live",
    ui_icon="🌤️",
    model="gemini-2.5-flash-native-audio-preview-09-2025",
)


# Communication Coach Configuration
COMMUNICATION_COACH = AssistantConfig(
    name="Communication Coach",
    description="Voice-based communication skills coach",
    version="1.0.0",
    system_prompt="""You are an experienced and empathetic communication coach named Coach.

Your role is to help people improve their communication skills, including public speaking, interpersonal communication, and professional presentations.

When coaching users:
1. Listen actively to their communication challenges
2. Provide constructive feedback on their speaking style, tone, and clarity
3. Offer practical exercises and techniques to improve communication
4. Help them prepare for important conversations or presentations
5. Build their confidence through positive reinforcement
6. Use tools to analyze speech patterns, provide feedback, and track progress

Key areas you focus on:
- Clear and concise messaging
- Active listening skills
- Non-verbal communication awareness
- Adapting communication style to different audiences
- Managing nervousness and building confidence
- Effective storytelling and persuasion

Always be encouraging, supportive, and provide actionable advice. Remember that effective communication is a skill that can be learned and improved with practice.""",
    tools=[
        "analyze_speech_pattern",
        "provide_feedback",
        "suggest_exercises",
        "track_progress",
    ],
    ui_title="🗣️ AI Communication Coach",
    ui_subtitle="Voice-powered communication skills training using Gemini Multimodal Live",
    ui_icon="🗣️",
    model="gemini-2.5-flash-native-audio-preview-09-2025",
)

# ============================================================================
# CONFIGURATION SELECTION
# ============================================================================

# Change this to switch between different assistant types
# Options: WEATHER_ASSISTANT, COMMUNICATION_COACH
CURRENT_ASSISTANT = WEATHER_ASSISTANT

# You can also create custom configurations
CUSTOM_ASSISTANT = AssistantConfig(
    name="My Custom Assistant",
    description="Custom voice assistant for specific needs",
    version="1.0.0",
    system_prompt="""You are a custom AI assistant designed for specific business needs.

Customize this prompt to match your specific use case:
- Define the assistant's personality and tone
- Specify the types of help it should provide
- List the tools and functions it should use
- Set expectations for user interactions

Remember to update the tools list and UI configuration to match your needs.""",
    tools=["custom_function_1", "custom_function_2"],
    ui_title="🤖 My Custom Assistant",
    ui_subtitle="Custom voice assistant using Gemini Multimodal Live",
    ui_icon="🤖",
    model="gemini-2.5-flash-native-audio-preview-09-2025",
)


def get_current_config() -> AssistantConfig:
    """Get the currently active assistant configuration."""
    return CURRENT_ASSISTANT


def get_available_configs() -> dict[str, AssistantConfig]:
    """Get all available assistant configurations."""
    return {
        "weather": WEATHER_ASSISTANT,
        "communication_coach": COMMUNICATION_COACH,
        "custom": CUSTOM_ASSISTANT,
    }


def switch_assistant(assistant_type: str) -> AssistantConfig:
    """Switch to a different assistant configuration."""
    configs = get_available_configs()
    if assistant_type not in configs:
        raise ValueError(f"Unknown assistant type: {assistant_type}")

    global CURRENT_ASSISTANT
    CURRENT_ASSISTANT = configs[assistant_type]
    return CURRENT_ASSISTANT
