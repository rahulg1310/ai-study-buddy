import os
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.ai import chat as ai
from app.ai import store
from app.ai.errors import explain_ai_error, log_ai_error
from app.ai.ingest import load_document, split_documents
from app.auth import get_current_user
from app.config import ALLOWED_EXTENSIONS, MAX_FILE_SIZE
from app.database import get_db
from app.models import Documents, User
from app.services import (
    delete_document_data,
    document_study_text,
    document_to_dict,
    get_user_document,
)
from app.utils.file import remove_file, resolve_path, save_file

router = APIRouter(tags=["documents"])


@router.post("/documents")
def upload_document(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    
    # 1. Check the file type BEFORE saving anything
    extension = os.path.splitext(file.filename or "")[1].lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Unsupported file type. Upload a PDF, DOCX or TXT file.")

    # 2. Save it (save_file stops and returns None if it goes over the size limit)
    saved = save_file(file, max_size=MAX_FILE_SIZE)
    if saved is None:
        raise HTTPException(status_code=413, detail="File size exceeds 25 MB.")
    file_path = saved["file_path"]

    document = Documents(
        title=file.filename,
        filename=file.filename,
        file_type=file.content_type,
        file_path=file_path,
        size=saved["size"],
        upload_date=datetime.now(),
        status="Processing",
        user_id=user.id,
        pages=0,
    )
    db.add(document)
    db.commit()
    db.refresh(document)

    def give_up(status_code, detail):
        # undo everything for this upload, then report the problem
        try:
            db.rollback()
            db.delete(document)
            db.commit()
        except Exception as cleanup_error:
            print(f"Could not remove the failed upload from the database: {cleanup_error}")
        remove_file(file_path)
        return HTTPException(status_code=status_code, detail=detail)

    # 3. Read the text out of the file
    try:
        pages = load_document(str(resolve_path(file_path)))
        chunks = split_documents(pages)
    except Exception as e:
        print(f"Could not read uploaded file {file.filename}: {e}")
        raise give_up(422, "This file couldn't be read. It may be damaged or password-protected.")
    if not chunks:
        raise give_up(422, "No text could be read from this file. If it is a scanned PDF, "
                           "try a version with selectable text.")

    # 4. Turn the chunks into embeddings (Gemini) and store them in Chroma
    try:
        chunk_ids = []
        for chunk in chunks:
            chunk_id = str(uuid.uuid4())
            chunk.metadata.update({
                "chunk_id": chunk_id,
                "document_id": document.id,
                "user_id": user.id,
                "filename": document.filename,
            })
            chunk_ids.append(chunk_id)
        store.add_chunks(chunks, chunk_ids)
    except Exception as e:
        log_ai_error(f"upload of {file.filename}", e)
        raise give_up(502, explain_ai_error(e))

    # 5. Mark it as ready
    document.status = "Uploaded"
    document.pages = len(pages)
    document.chunk_ids = chunk_ids
    db.commit()
    db.refresh(document)
    return document_to_dict(document)


@router.get("/documents")
def list_documents(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    documents = (
        db.query(Documents)
        .filter(Documents.user_id == user.id)
        .order_by(Documents.upload_date.desc(), Documents.id.desc())
        .all()
    )
    return {"documents": [document_to_dict(doc) for doc in documents]}


@router.delete("/documents/{document_id}")
def delete_document(
    document_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    document = get_user_document(db, user, document_id)
    delete_document_data(db, document)
    db.commit()
    return {"message": "Document deleted successfully"}


@router.get("/documents/{document_id}/summary")
def get_summary(
    document_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns the saved summary, generating it the first time."""
    document = get_user_document(db, user, document_id)
    if not document.summary:
        text = document_study_text(document, max_chars=30000)
        document.summary = ai.generate_summary(text, document.title)
        db.commit()
    return {"document_id": document.id, "summary": document.summary}


@router.post("/documents/{document_id}/summary")
def regenerate_summary(
    document_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    document = get_user_document(db, user, document_id)
    text = document_study_text(document, max_chars=30000)
    document.summary = ai.generate_summary(text, document.title)
    db.commit()
    return {"document_id": document.id, "summary": document.summary}
