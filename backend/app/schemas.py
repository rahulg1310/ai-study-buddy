from datetime import date
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


# ---------- auth / profile ----------

class SignUpRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class SignInRequest(BaseModel):
    email: EmailStr
    password: str


class GoogleSignInRequest(BaseModel):
    credentials: str


class UpdateProfileRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class ChangePasswordRequest(BaseModel):
    current_password: str = ""
    new_password: str = Field(min_length=8, max_length=128)


class DeleteAccountRequest(BaseModel):
    confirm: str  # must be the word DELETE


# ---------- study tools ----------

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class FlashcardGenerateRequest(BaseModel):
    count: int = Field(default=5, ge=1, le=10)


class FlashcardReviewRequest(BaseModel):
    known: bool


class QuizAttemptRequest(BaseModel):
    # the option index the user picked for each question (None = skipped)
    answers: list[Optional[int]]


# ---------- study plan ----------

class StudyPlanRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=120)
    exam_date: date
    start_date: Optional[date] = None  # the user's "today" (their time zone)
    document_ids: list[int] = Field(min_length=1)
    minutes_per_day: int = Field(default=60, ge=15, le=600)


class TaskUpdateRequest(BaseModel):
    completed: bool


class RescheduleRequest(BaseModel):
    today: Optional[date] = None
