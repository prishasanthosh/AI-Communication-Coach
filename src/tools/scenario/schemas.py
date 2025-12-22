from pydantic import BaseModel, Field


class ScenarioRequest(BaseModel):
    industry: str = Field(..., description="User's industry")
    role: str = Field(..., description="User's role or job position")
    level: str = Field(
        ..., description="Language level", pattern="^(beginner|intermediate|advanced)$"
    )
    topic: str | None = Field(None, description="Optional conversation topic")
    personalization_note: str | None = Field(
        None, description="Optional personalization details"
    )


class ScenarioResponse(BaseModel):
    title: str = Field(..., description="Short scenario title")
    description: str = Field(..., description="Two-line scenario explanation")
    duration: int = Field(..., description="Scenario duration in minutes")
