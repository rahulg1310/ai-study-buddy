import secrets

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import create_access_token, get_google_user, hash_password, verify_password
from app.database import get_db
from app.models import User
from app.schemas import GoogleSignInRequest, SignInRequest, SignUpRequest

router = APIRouter(tags=["auth"])


def user_to_dict(user: User) -> dict:
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "auth_provider": user.auth_provider or "email",
        "created_at": user.created_at,
    }


def login_response(user: User, message: str) -> dict:
    return {"message": message, "token": create_access_token(user.id), "user": user_to_dict(user)}


@router.post("/signup")
def signup(request: SignUpRequest, db: Session = Depends(get_db)):
    email = request.email.lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="An account with this email already exists")
    user = User(
        name=request.name.strip(),
        email=email,
        hashed_password=hash_password(request.password),
        auth_provider="email",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return login_response(user, "User created successfully")


@router.post("/signin")
def signin(request: SignInRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == request.email.lower()).first()
    # Same message for "no such user" and "wrong password", so nobody can
    # use the login form to check which emails are registered.
    if not user or not verify_password(request.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return login_response(user, "Login successful")


@router.post("/google-signin")
def google_signin(request: GoogleSignInRequest, db: Session = Depends(get_db)):
    google_user = get_google_user(request.credentials)
    if not google_user or not google_user.get("email"):
        raise HTTPException(status_code=401, detail="Invalid Google credentials")
    if google_user.get("email_verified") is False:
        raise HTTPException(status_code=401, detail="Your Google email is not verified")

    email = google_user["email"].lower()
    user = db.query(User).filter(User.email == email).first()
    if not user:
        # First time with Google: create the account automatically.
        # They get a random password they don't know; they can set one in Profile.
        user = User(
            name=google_user.get("name") or email.split("@")[0],
            email=email,
            hashed_password=hash_password(secrets.token_urlsafe(32)),
            auth_provider="google",
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return login_response(user, "Google login successful")
