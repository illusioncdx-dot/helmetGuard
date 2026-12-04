from pydantic import BaseModel, Field


class AnalyzeSettings(BaseModel):
    save_threshold: float = Field(default=0.70, ge=0.25, le=0.95)
    sample_fps: float = Field(default=2, ge=0.5, le=10)


class ReviewUpdate(BaseModel):
    review_status: str = Field(pattern="^(Pending|Confirmed|Dismissed)$")
    review_note: str = Field(default="", max_length=2000)
