"""Helpers shared by several routers."""
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.ai import store
from app.ai.ingest import load_document
from app.utils.file import remove_file, resolve_path
from app.models import (
    ChatMessage,
    Documents,
    Flashcard,
    FlashcardReview,
    Quiz,
    QuizAttempt,
    StudyPlan,
    StudyTask,
    User,
)


def get_user_document(db: Session, user: User, document_id: int) -> Documents:
    """Return the document only if it belongs to this user, otherwise 404."""
    document = (
        db.query(Documents)
        .filter(Documents.id == document_id, Documents.user_id == user.id)
        .first()
    )
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    return document


def document_to_dict(doc: Documents) -> dict:
    return {
        "id": doc.id,
        "title": doc.title,
        "filename": doc.filename,
        "file_type": doc.file_type,
        "size": doc.size,
        "status": doc.status,
        "upload_date": doc.upload_date,
        "pages": doc.pages,
        "has_summary": bool(doc.summary),
    }


def document_study_text(document: Documents, max_chars=24000, shuffle=False) -> str:
    """
    Text to send to the AI for quizzes/flashcards/summaries.
    Uses the stored chunks (fast, and capped in size so big PDFs work).
    Falls back to reading the file if the chunks can't be loaded.
    """
    try:
        pairs = store.get_document_chunks(document.id)
    except Exception as e:
        print(f"Could not read chunks for document {document.id}: {e}")
        pairs = []

    full_path = resolve_path(document.file_path)
    if not pairs and full_path and full_path.exists():
        pages = load_document(str(full_path))
        pairs = [(p.page_content, p.metadata) for p in pages if p.page_content.strip()]

    text = store.pick_text(pairs, max_chars=max_chars, shuffle=shuffle)
    if not text.strip():
        raise HTTPException(status_code=422, detail="No readable text found in this document.")
    return text


def delete_document_data(db: Session, document: Documents):
    """Delete a document and EVERYTHING linked to it (no foreign key errors)."""
    doc_id = document.id
    quiz_ids = [q.id for q in db.query(Quiz.id).filter(Quiz.document_id == doc_id)]
    if quiz_ids:
        db.query(QuizAttempt).filter(QuizAttempt.quiz_id.in_(quiz_ids)).delete(synchronize_session=False)
    db.query(QuizAttempt).filter(QuizAttempt.document_id == doc_id).delete(synchronize_session=False)
    db.query(Quiz).filter(Quiz.document_id == doc_id).delete(synchronize_session=False)

    card_ids = [c.id for c in db.query(Flashcard.id).filter(Flashcard.document_id == doc_id)]
    if card_ids:
        db.query(FlashcardReview).filter(FlashcardReview.flashcard_id.in_(card_ids)).delete(synchronize_session=False)
    db.query(FlashcardReview).filter(FlashcardReview.document_id == doc_id).delete(synchronize_session=False)
    db.query(Flashcard).filter(Flashcard.document_id == doc_id).delete(synchronize_session=False)

    db.query(ChatMessage).filter(ChatMessage.document_id == doc_id).delete(synchronize_session=False)

    # Study plan tasks stay, they just stop pointing at the deleted document
    db.query(StudyTask).filter(StudyTask.document_id == doc_id).update(
        {StudyTask.document_id: None}, synchronize_session=False
    )

    try:
        store.delete_chunks(document.chunk_ids or [])
    except Exception as e:
        print(f"Could not delete vectors for document {doc_id}: {e}")

    remove_file(document.file_path)

    db.delete(document)


def delete_user_data(db: Session, user: User):
    """Delete a user's account and all of their data."""
    for document in db.query(Documents).filter(Documents.user_id == user.id).all():
        delete_document_data(db, document)
    plan_ids = [p.id for p in db.query(StudyPlan.id).filter(StudyPlan.user_id == user.id)]
    if plan_ids:
        db.query(StudyTask).filter(StudyTask.plan_id.in_(plan_ids)).delete(synchronize_session=False)
    db.query(StudyPlan).filter(StudyPlan.user_id == user.id).delete(synchronize_session=False)
    db.delete(user)
