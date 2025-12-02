from pydantic import BaseModel, Field

# ------------------------ OVERALL SCORES ------------------------


class OverallScores(BaseModel):
    fluency: float = Field(..., ge=0.0, le=10.0)
    pronunciation: float = Field(..., ge=0.0, le=10.0)
    grammar: float = Field(..., ge=0.0, le=10.0)
    vocabulary: float = Field(..., ge=0.0, le=10.0)


# ------------------------ FLUENCY ------------------------


class FluencyAnalysis(BaseModel):
    speech_length: str | None = None
    speaking_rate: str | None = None
    pause_fillers: list[str] = Field(default_factory=list)
    long_pauses: int = 0


# ------------------------ PRONUNCIATION ------------------------


class PronunciationItem(BaseModel):
    word: str
    accuracy_score: float | None = Field(None, ge=0.0, le=100.0)


class PronunciationAnalysis(BaseModel):
    mispronounced_words: list[PronunciationItem] = Field(default_factory=list)


# ------------------------ GRAMMAR ------------------------


class GrammarErrorItem(BaseModel):
    error: str
    correction: str


class GrammarAnalysis(BaseModel):
    errors: list[GrammarErrorItem] = Field(default_factory=list)


# ------------------------ VOCABULARY ------------------------


class VocabularySuggestion(BaseModel):
    word: str
    better_alternative: str


class VocabularyAnalysis(BaseModel):
    suggestions: list[VocabularySuggestion] = Field(default_factory=list)


# ------------------------ FINAL FEEDBACK ------------------------


class FeedbackResponse(BaseModel):
    overall_scores: OverallScores
    fluency_analysis: FluencyAnalysis
    pronunciation: PronunciationAnalysis
    grammar_analysis: GrammarAnalysis
    vocabulary_analysis: VocabularyAnalysis
    overall_summary: str | None = None
