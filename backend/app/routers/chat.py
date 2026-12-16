from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.ai import chat as ai
from app.auth import get_current_user
from app.database import get_db
from app.models import ChatMessage, User
from app.schemas import ChatRequest
from app.services import get_user_document

router = APIRouter(tags=["chat"])


def message_to_dict(message: ChatMessage) -> dict:
    return {
        "id": message.id,
        "role": message.role,
        "content": message.content,
        "sources": message.sources or [],
        "created_at": message.created_at,
    }


@router.post("/documents/{document_id}/chat")
def chat(
    document_id: int,
    request: ChatRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_user_document(db, user, document_id)

    # last 8 messages, oldest first, so the AI understands follow-up questions
    history = (
        db.query(ChatMessage)
        .filter(ChatMessage.user_id == user.id, ChatMessage.document_id == document_id)
        .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
        .limit(8)
        .all()
    )
    history.reverse()

    answer, sources = ai.ask_question(request.message, document_id, history)

    user_message = ChatMessage(
        role="user", content=request.message, document_id=document_id, user_id=user.id
    )
    db.add(user_message)
    db.flush()  # so the user message gets an earlier id/time than the answer
    assistant_message = ChatMessage(
        role="assistant",
        content=answer,
        sources=sources,
        document_id=document_id,
        user_id=user.id,
    )
    db.add(assistant_message)
    db.commit()
    db.refresh(user_message)
    db.refresh(assistant_message)
    return {
        "answer": answer,
        "sources": sources,
        "user_message": message_to_dict(user_message),
        "assistant_message": message_to_dict(assistant_message),
    }


@router.get("/documents/{document_id}/chat")
def get_chat(
    document_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_user_document(db, user, document_id)
    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.document_id == document_id, ChatMessage.user_id == user.id)
        .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
        .all()
    )
    return [message_to_dict(m) for m in messages]


@router.delete("/documents/{document_id}/chat")
def clear_chat(
    document_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_user_document(db, user, document_id)
    db.query(ChatMessage).filter(
        ChatMessage.document_id == document_id, ChatMessage.user_id == user.id
    ).delete(synchronize_session=False)
    db.commit()
    return {"message": "Chat cleared"}
