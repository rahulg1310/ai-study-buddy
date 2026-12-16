from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai import chat as ai
from app.auth import get_current_user
from app.database import get_db
from app.models import Quiz, QuizAttempt, User
from app.schemas import QuizAttemptRequest
from app.services import document_study_text, get_user_document

router = APIRouter(tags=["quizzes"])


def attempt_to_dict(attempt: QuizAttempt) -> dict:
    return {
        "id": attempt.id,
        "quiz_id": attempt.quiz_id,
        "document_id": attempt.document_id,
        "score": attempt.score,
        "total": attempt.total,
        "percentage": round(attempt.score / attempt.total * 100) if attempt.total else 0,
        "answers": attempt.answers or [],
        "created_at": attempt.created_at,
    }


def quiz_to_dict(quiz: Quiz, attempts: list[QuizAttempt]) -> dict:
    best = max(attempts, key=lambda a: a.score / a.total if a.total else 0, default=None)
    last = max(attempts, key=lambda a: a.created_at, default=None)
    return {
        "id": quiz.id,
        "title": quiz.title,
        "document_id": quiz.document_id,
        "created_at": quiz.created_at,
        "questions": quiz.questions or [],
        "attempt_count": len(attempts),
        "best_score": attempt_to_dict(best) if best else None,
        "last_score": attempt_to_dict(last) if last else None,
    }


def get_user_quiz(db: Session, user: User, quiz_id: int) -> Quiz:
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id, Quiz.user_id == user.id).first()
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")
    return quiz


@router.get("/documents/{document_id}/quizzes")
def list_quizzes(
    document_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_user_document(db, user, document_id)
    quizzes = (
        db.query(Quiz)
        .filter(Quiz.document_id == document_id, Quiz.user_id == user.id)
        .order_by(Quiz.id.asc())
        .all()
    )
    attempts = db.query(QuizAttempt).filter(
        QuizAttempt.user_id == user.id,
        QuizAttempt.quiz_id.in_([q.id for q in quizzes] or [-1]),
    ).all()
    by_quiz = {}
    for attempt in attempts:
        by_quiz.setdefault(attempt.quiz_id, []).append(attempt)
    return [quiz_to_dict(q, by_quiz.get(q.id, [])) for q in quizzes]


@router.post("/documents/{document_id}/quizzes")
def generate_quiz(
    document_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    document = get_user_document(db, user, document_id)
    existing_quizzes = (
        db.query(Quiz).filter(Quiz.document_id == document_id, Quiz.user_id == user.id).all()
    )
    existing_questions = [
        item["question"]
        for quiz in existing_quizzes
        for item in (quiz.questions or [])
        if isinstance(item, dict) and "question" in item
    ]

    text = document_study_text(document, shuffle=True)
    questions = ai.generate_quiz(text, existing_questions)

    number = len(existing_quizzes) + 1
    quiz = Quiz(
        title=f"{document.title} — Quick Check" if number == 1 else f"{document.title} — Quiz {number}",
        questions=questions,
        document_id=document_id,
        user_id=user.id,
    )
    db.add(quiz)
    db.commit()
    db.refresh(quiz)
    return quiz_to_dict(quiz, [])


@router.post("/quizzes/{quiz_id}/attempts")
def submit_attempt(
    quiz_id: int,
    request: QuizAttemptRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """The score is calculated here on the server, not trusted from the browser."""
    quiz = get_user_quiz(db, user, quiz_id)
    questions = quiz.questions or []
    if len(request.answers) != len(questions):
        raise HTTPException(status_code=400, detail="Number of answers does not match the quiz")

    score = sum(
        1 for answer, question in zip(request.answers, questions)
        if answer is not None and answer == question.get("correct_answer")
    )
    attempt = QuizAttempt(
        quiz_id=quiz.id,
        document_id=quiz.document_id,
        user_id=user.id,
        score=score,
        total=len(questions),
        answers=request.answers,
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)
    return attempt_to_dict(attempt)


@router.get("/quizzes/{quiz_id}/attempts")
def list_attempts(
    quiz_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_user_quiz(db, user, quiz_id)
    attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.quiz_id == quiz_id, QuizAttempt.user_id == user.id)
        .order_by(QuizAttempt.created_at.desc())
        .all()
    )
    return [attempt_to_dict(a) for a in attempts]


@router.delete("/quizzes/{quiz_id}")
def delete_quiz(
    quiz_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    quiz = get_user_quiz(db, user, quiz_id)
    db.query(QuizAttempt).filter(QuizAttempt.quiz_id == quiz.id).delete(synchronize_session=False)
    db.delete(quiz)
    db.commit()
    return {"message": "Quiz deleted"}
