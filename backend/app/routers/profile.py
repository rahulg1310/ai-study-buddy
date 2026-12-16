from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user, hash_password, verify_password
from app.database import get_db
from app.models import Documents, Flashcard, QuizAttempt, StudyPlan, User
from app.routers.auth import user_to_dict
from app.schemas import ChangePasswordRequest, DeleteAccountRequest, UpdateProfileRequest
from app.services import delete_user_data

router = APIRouter(prefix="/me", tags=["profile"])


@router.get("")
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {
        **user_to_dict(user),
        "stats": {
            "documents": db.query(Documents).filter(Documents.user_id == user.id).count(),
            "flashcards": db.query(Flashcard).filter(Flashcard.user_id == user.id).count(),
            "quiz_attempts": db.query(QuizAttempt).filter(QuizAttempt.user_id == user.id).count(),
            "study_plans": db.query(StudyPlan).filter(StudyPlan.user_id == user.id).count(),
        },
    }


@router.put("")
def update_me(
    request: UpdateProfileRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user.name = request.name.strip()
    db.commit()
    db.refresh(user)
    return user_to_dict(user)


@router.put("/password")
def change_password(
    request: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Google-only accounts have never had a password, so they can set one directly.
    if user.auth_provider != "google":
        if not verify_password(request.current_password, user.hashed_password):
            raise HTTPException(status_code=400, detail="Current password is incorrect")
    user.hashed_password = hash_password(request.new_password)
    user.auth_provider = "email"
    db.commit()
    return {"message": "Password updated"}


@router.delete("")
def delete_me(
    request: DeleteAccountRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if request.confirm != "DELETE":
        raise HTTPException(status_code=400, detail='Type DELETE to confirm')
    delete_user_data(db, user)
    db.commit()
    return {"message": "Account deleted"}
