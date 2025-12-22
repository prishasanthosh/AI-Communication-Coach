"""Application configuration management."""

from dotenv import load_dotenv
from pydantic_settings import BaseSettings

load_dotenv(override=True)


class Settings(BaseSettings):
    """Application settings."""

    # Gemini + Pipecat Configuration
    GEMINI_API_KEY: str | None = None
    PIPECAT_API_KEY: str | None = None
    PIPECAT_HOST: str | None = "wss://api.pipecat.ai"

    # API Configuration
    API_KEY: str = "your-secret-api-key-here"

    # CORS Configuration
    CORS_ORIGINS: str = (
        "http://localhost:3000,http://localhost:8000,http://localhost:5173,"
        "http://127.0.0.1:3000,http://127.0.0.1:8000,http://127.0.0.1:5173"
    )

    # Logging Configuration (default WARNING to reduce console noise)
    LOG_LEVEL: str = "DEBUG"

    # Environment
    ENVIRONMENT: str = "development"


settings = Settings()
