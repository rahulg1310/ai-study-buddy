from datetime import datetime, timedelta, timezone

import bcrypt
import requests
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.config import ACCESS_TOKEN_DAYS, ALGORITHM, JWT_SECRET_KEY
from app.database import get_db
from app.models import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="signin")


# ---------- passwords ----------
# bcrypt only looks at the first 72 bytes of a password, so we cut it there.
# (We use the bcrypt library directly: passlib 1.7.4 is broken with bcrypt 4.1+.)
# Hashes made earlier by passlib are normal bcrypt hashes and still verify.

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8")[:72], bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8")[:72], hashed_password.encode("utf-8"))
    except ValueError:
        return False


# ---------- tokens ----------

def create_access_token(user_id: int) -> str:
    payload = {
        "user_id": user_id,
        "exp": datetime.now(timezone.utc) + timedelta(days=ACCESS_TOKEN_DAYS),
    }
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str):
    try:
        return jwt.decode(token, JWT_SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """
    Use this in any route that needs a logged-in user:
        user: User = Depends(get_current_user)
    Returns 401 if the token is missing, expired, invalid, or the user was deleted.
    """
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Your session has expired. Please sign in again.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    details = decode_access_token(token)
    if not details or "user_id" not in details:
        raise unauthorized
    user = db.query(User).filter(User.id == details["user_id"]).first()
    if not user:
        raise unauthorized
    return user


# ---------- Google ----------

def get_google_user(access_token: str):
    """Ask Google who owns this access token. Returns None if it is invalid."""
    try:
        response = requests.get(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10,
        )
    except requests.RequestException:
        return None
    if response.status_code != 200:
        return None
    return response.json()
