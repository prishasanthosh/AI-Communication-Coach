"""Application configuration management."""

from dotenv import load_dotenv
from pydantic_settings import BaseSettings

load_dotenv(override=True)


class Settings(BaseSettings):
    """Application settings."""

    # API Configuration
    API_KEY: str = "your-secret-api-key-here"

    # CORS Configuration
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:8000"

    # Logging Configuration
    LOG_LEVEL: str = "INFO"

    # Environment
    ENVIRONMENT: str = "development"


settings = Settings()
