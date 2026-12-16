from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import (
    ChatMessage,
    Documents,
    Flashcard,
    FlashcardReview,
    Quiz,
    QuizAttempt,
    StudyTask,
    User,
    utcnow,
)

router = APIRouter(tags=["analytics"])


def streaks(active_days: set, today: date):
    """
    current: days in a row up to today (if nothing yet today, counting from
             yesterday still keeps the streak alive)
    longest: best run ever
    """
    current = 0
    day = today if today in active_days else today - timedelta(days=1)
    while day in active_days:
        current += 1
        day -= timedelta(days=1)

    longest = run = 0
    previous = None
    for day in sorted(active_days):
        run = run + 1 if previous and day - previous == timedelta(days=1) else 1
        longest = max(longest, run)
        previous = day
    return current, longest


@router.get("/analytics")
def analytics(
    today: Optional[date] = Query(default=None, description="The user's local date"),
    tz_offset: int = Query(default=0, description="JavaScript getTimezoneOffset() in minutes"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    today = today or date.today()
    shift = timedelta(minutes=-tz_offset)  # UTC -> user's local time

    def local_day(dt):
        return (dt + shift).date()

    documents = db.query(Documents).filter(Documents.user_id == user.id).all()
    doc_titles = {d.id: d.title for d in documents}
    cards = db.query(Flashcard).filter(Flashcard.user_id == user.id).all()
    attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == user.id)
        .order_by(QuizAttempt.created_at.asc())
        .all()
    )
    reviews = db.query(FlashcardReview).filter(FlashcardReview.user_id == user.id).all()
    questions = (
        db.query(ChatMessage)
        .filter(ChatMessage.user_id == user.id, ChatMessage.role == "user")
        .all()
    )
    done_tasks = (
        db.query(StudyTask)
        .filter(StudyTask.user_id == user.id, StudyTask.completed.is_(True))
        .all()
    )
    quiz_count = db.query(Quiz).filter(Quiz.user_id == user.id).count()

    # ---- activity per day (last 14 days) + streaks
    events = (
        [("questions", m.created_at) for m in questions]
        + [("cards_reviewed", r.created_at) for r in reviews]
        + [("quizzes_taken", a.created_at) for a in attempts]
        + [("tasks_completed", t.completed_at) for t in done_tasks if t.completed_at]
    )
    active_days = {local_day(when) for _, when in events}
    window = [today - timedelta(days=i) for i in range(13, -1, -1)]
    activity = {d: {"questions": 0, "cards_reviewed": 0, "quizzes_taken": 0, "tasks_completed": 0} for d in window}
    for kind, when in events:
        day = local_day(when)
        if day in activity:
            activity[day][kind] += 1
    current_streak, longest_streak = streaks(active_days, today)

    # ---- flashcards
    now = utcnow()
    known = sum(1 for c in cards if c.review_count > 0 and c.box >= 2)
    new = sum(1 for c in cards if c.review_count == 0)
    due = sum(1 for c in cards if c.next_review_at is None or c.next_review_at <= now)

    # ---- quizzes
    percentages = [a.score / a.total * 100 for a in attempts if a.total]
    average_score = round(sum(percentages) / len(percentages)) if percentages else None

    # ---- per document
    per_document = []
    for doc in documents:
        doc_cards = [c for c in cards if c.document_id == doc.id]
        doc_attempts = [a for a in attempts if a.document_id == doc.id and a.total]
        doc_avg = (
            round(sum(a.score / a.total * 100 for a in doc_attempts) / len(doc_attempts))
            if doc_attempts else None
        )
        per_document.append({
            "document_id": doc.id,
            "title": doc.title,
            "flashcards": len(doc_cards),
            "flashcards_known": sum(1 for c in doc_cards if c.review_count > 0 and c.box >= 2),
            "quiz_attempts": len(doc_attempts),
            "average_score": doc_avg,
            "questions_asked": sum(1 for m in questions if m.document_id == doc.id),
        })
    scored = [d for d in per_document if d["average_score"] is not None]
    weakest = min(scored, key=lambda d: d["average_score"]) if scored else None

    return {
        "totals": {
            "documents": len(documents),
            "flashcards": len(cards),
            "flashcards_new": new,
            "flashcards_learning": len(cards) - new - known,
            "flashcards_known": known,
            "flashcards_due": due,
            "cards_reviewed": len(reviews),
            "quizzes": quiz_count,
            "quiz_attempts": len(attempts),
            "average_score": average_score,
            "questions_asked": len(questions),
            "tasks_completed": len(done_tasks),
            "study_minutes": sum(t.minutes or 0 for t in done_tasks),
        },
        "streak": {"current": current_streak, "longest": longest_streak, "active_today": today in active_days},
        "activity": [{"date": d, **counts} for d, counts in activity.items()],
        "recent_scores": [
            {
                "date": local_day(a.created_at),
                "percentage": round(a.score / a.total * 100) if a.total else 0,
                "score": a.score,
                "total": a.total,
                "document_title": doc_titles.get(a.document_id, "Deleted document"),
            }
            for a in attempts[-10:]
        ],
        "per_document": per_document,
        "weakest_document": weakest,
    }
