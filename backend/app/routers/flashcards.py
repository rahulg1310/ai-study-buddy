from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai import chat as ai
from app.auth import get_current_user
from app.database import get_db
from app.models import Flashcard, FlashcardReview, User, utcnow
from app.schemas import FlashcardGenerateRequest, FlashcardReviewRequest
from app.services import document_study_text, get_user_document

router = APIRouter(tags=["flashcards"])

# Leitner boxes: how many days until the next review after each "I knew it"
BOX_INTERVAL_DAYS = [0, 1, 3, 7, 14, 30]
MAX_BOX = len(BOX_INTERVAL_DAYS) - 1


def card_status(card: Flashcard) -> str:
    if card.review_count == 0:
        return "new"
    if card.box >= 2:
        return "known"
    return "learning"


def card_to_dict(card: Flashcard) -> dict:
    now = utcnow()
    return {
        "id": card.id,
        "document_id": card.document_id,
        "question": card.question,
        "answer": card.answer,
        "box": card.box,
        "status": card_status(card),
        "review_count": card.review_count,
        "correct_count": card.correct_count,
        "next_review_at": card.next_review_at,
        "last_reviewed_at": card.last_reviewed_at,
        "due": card.next_review_at is None or card.next_review_at <= now,
        "created_at": card.created_at,
    }


def get_user_card(db: Session, user: User, card_id: int) -> Flashcard:
    card = db.query(Flashcard).filter(Flashcard.id == card_id, Flashcard.user_id == user.id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Flashcard not found")
    return card


@router.get("/documents/{document_id}/flashcards")
def list_flashcards(
    document_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_user_document(db, user, document_id)
    cards = (
        db.query(Flashcard)
        .filter(Flashcard.document_id == document_id, Flashcard.user_id == user.id)
        .order_by(Flashcard.id.asc())
        .all()
    )
    return [card_to_dict(card) for card in cards]


@router.post("/documents/{document_id}/flashcards")
def generate_flashcards(
    document_id: int,
    request: FlashcardGenerateRequest = FlashcardGenerateRequest(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generate NEW cards (the AI is told which questions already exist) and save them."""
    document = get_user_document(db, user, document_id)
    existing_questions = [
        q for (q,) in db.query(Flashcard.question).filter(
            Flashcard.document_id == document_id, Flashcard.user_id == user.id
        )
    ]
    text = document_study_text(document, shuffle=True)
    new_cards = ai.generate_flashcards(text, existing_questions, count=request.count)

    saved = []
    for item in new_cards:
        card = Flashcard(
            document_id=document_id,
            user_id=user.id,
            question=item["question"],
            answer=item["answer"],
            next_review_at=utcnow(),
        )
        db.add(card)
        saved.append(card)
    db.commit()
    for card in saved:
        db.refresh(card)
    return [card_to_dict(card) for card in saved]


@router.post("/flashcards/{card_id}/review")
def review_flashcard(
    card_id: int,
    request: FlashcardReviewRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    card = get_user_card(db, user, card_id)
    now = utcnow()
    if request.known:
        card.box = min(card.box + 1, MAX_BOX)
        card.correct_count += 1
    else:
        card.box = 0  # back to the start, see it again soon
    card.review_count += 1
    card.last_reviewed_at = now
    card.next_review_at = now + timedelta(days=BOX_INTERVAL_DAYS[card.box])

    db.add(FlashcardReview(
        flashcard_id=card.id,
        document_id=card.document_id,
        user_id=user.id,
        known=request.known,
    ))
    db.commit()
    db.refresh(card)
    return card_to_dict(card)


@router.delete("/flashcards/{card_id}")
def delete_flashcard(
    card_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    card = get_user_card(db, user, card_id)
    db.query(FlashcardReview).filter(FlashcardReview.flashcard_id == card.id).delete(synchronize_session=False)
    db.delete(card)
    db.commit()
    return {"message": "Flashcard deleted"}
