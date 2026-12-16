from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, Integer, String, Text

from app.database import Base, JSONType


def utcnow():
    # Stored without timezone info, always in UTC
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    auth_provider = Column(String, default="email")  # "email" or "google"
    created_at = Column(DateTime, default=utcnow)


class Documents(Base):
    __tablename__ = "documents"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    filename = Column(String)
    file_type = Column(String)
    file_path = Column(String)
    size = Column(Integer)
    upload_date = Column(DateTime)
    status = Column(String)
    user_id = Column(Integer, ForeignKey("users.id"))
    pages = Column(Integer)
    chunk_ids = Column(JSONType, default=list)
    summary = Column(Text)


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    id = Column(Integer, primary_key=True)
    role = Column(String)
    content = Column(String)
    sources = Column(JSONType, default=list)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    document_id = Column(Integer, ForeignKey("documents.id"))
    user_id = Column(Integer, ForeignKey("users.id"))


class Quiz(Base):
    __tablename__ = "quizzes"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False, default="Generated Quiz")
    created_at = Column(DateTime, default=utcnow, nullable=False)
    questions = Column(JSONType, default=list)
    document_id = Column(Integer, ForeignKey("documents.id"))
    user_id = Column(Integer, ForeignKey("users.id"))


class QuizAttempt(Base):
    """One finished run through a quiz, so scores are kept for analytics."""
    __tablename__ = "quiz_attempts"
    id = Column(Integer, primary_key=True, index=True)
    quiz_id = Column(Integer, ForeignKey("quizzes.id"), nullable=False)
    document_id = Column(Integer, ForeignKey("documents.id"))
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    score = Column(Integer, nullable=False)
    total = Column(Integer, nullable=False)
    answers = Column(JSONType, default=list)
    created_at = Column(DateTime, default=utcnow, nullable=False)


class Flashcard(Base):
    """
    A saved flashcard. Uses the Leitner box system for spaced repetition:
    box 0 = review again today, each "I knew it" moves the card up a box
    and pushes the next review further away (1, 3, 7, 14, 30 days).
    """
    __tablename__ = "flashcards"
    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=False)
    box = Column(Integer, default=0, nullable=False)
    review_count = Column(Integer, default=0, nullable=False)
    correct_count = Column(Integer, default=0, nullable=False)
    next_review_at = Column(DateTime, default=utcnow)
    last_reviewed_at = Column(DateTime)
    created_at = Column(DateTime, default=utcnow, nullable=False)


class FlashcardReview(Base):
    """Log of every flashcard review — used for streaks and analytics."""
    __tablename__ = "flashcard_reviews"
    id = Column(Integer, primary_key=True)
    flashcard_id = Column(Integer, ForeignKey("flashcards.id"), nullable=False)
    document_id = Column(Integer, ForeignKey("documents.id"))
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    known = Column(Boolean, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)


class StudyPlan(Base):
    __tablename__ = "study_plans"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    title = Column(String, nullable=False)
    exam_date = Column(Date, nullable=False)
    start_date = Column(Date, nullable=False)
    minutes_per_day = Column(Integer, default=60)
    document_ids = Column(JSONType, default=list)
    created_at = Column(DateTime, default=utcnow, nullable=False)


class StudyTask(Base):
    __tablename__ = "study_tasks"
    id = Column(Integer, primary_key=True, index=True)
    plan_id = Column(Integer, ForeignKey("study_plans.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    document_id = Column(Integer, ForeignKey("documents.id"))
    date = Column(Date, nullable=False)
    title = Column(String, nullable=False)
    description = Column(Text)
    task_type = Column(String, default="study")  # study | flashcards | quiz | review
    minutes = Column(Integer, default=30)
    completed = Column(Boolean, default=False, nullable=False)
    completed_at = Column(DateTime)
    position = Column(Integer, default=0)
