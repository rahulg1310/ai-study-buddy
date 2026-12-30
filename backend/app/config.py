"""Central place for all settings. Every value comes from backend/.env."""
import os
from pathlib import Path

from dotenv import load_dotenv

# The backend folder (the one that contains app/, uploads/, chroma_db/ and .env).
# Using it for every path means the app works no matter which folder you
# start uvicorn from.
BACKEND_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BACKEND_DIR / ".env")


def _env(name, default=None):
    """Read a setting and remove accidental spaces or quotes around it."""
    value = os.getenv(name)
    if value is None:
        return default
    value = value.strip().strip('"').strip("'").strip()
    return value or default


def _path(name, default):
    path = Path(_env(name, default))
    return path if path.is_absolute() else BACKEND_DIR / path


def _database_url(url: str) -> str:
    """
    Make the database address work with the installed driver (psycopg 3).
    Supabase and other hosts sometimes give "postgres://..." which SQLAlchemy
    does not accept, and older code used "postgresql+psycopg2://...".
    """
    for old in ("postgres://", "postgresql://", "postgresql+psycopg2://"):
        if url.startswith(old):
            return "postgresql+psycopg://" + url[len(old):]
    return url


# Database — PostgreSQL (e.g. Supabase) in normal use. Falls back to a local
# SQLite file so the app (and the tests) can still start without Postgres.
DATABASE_URL = _database_url(_env("DATABASE_URL", f"sqlite:///{BACKEND_DIR / 'grace.db'}"))

# Auth
JWT_SECRET_KEY = _env("JWT_SECRET_KEY", "change-me-in-env")
ALGORITHM = _env("ALGORITHM", "HS256")
ACCESS_TOKEN_DAYS = int(_env("ACCESS_TOKEN_DAYS", "7"))
GOOGLE_CLIENT_ID = _env("GOOGLE_CLIENT_ID")

# AI
GOOGLE_API_KEY = _env("GOOGLE_API_KEY") or _env("GEMINI_API_KEY")
GEMINI_MODEL = _env("GEMINI_MODEL", "gemini-3.1-flash-lite")
EMBEDDING_MODEL = _env("EMBEDDING_MODEL", "models/gemini-embedding-001")
# gemini-embedding-001 gives 3072 numbers per chunk. Your saved chroma_db uses
# 3072, so keep this unless you delete chroma_db and upload everything again.
EMBEDDING_DIMENSIONS = int(_env("EMBEDDING_DIMENSIONS", "3072"))
AI_MAX_RETRIES = int(_env("AI_MAX_RETRIES", "2"))
AI_TIMEOUT_SECONDS = float(_env("AI_TIMEOUT_SECONDS", "90"))

# Storage
UPLOAD_FOLDER = _path("UPLOAD_FOLDER", "uploads")
CHROMA_DIR = _path("CHROMA_DIR", "chroma_db")
MAX_FILE_SIZE = 25 * 1024 * 1024  # 25 MB
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}

# CORS — which websites may call the API.
# Any localhost / 127.0.0.1 port is always allowed (Vite moves to 5174, 5175...
# when 5173 is busy). Add other sites (e.g. a deployed frontend) here.
FRONTEND_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in (_env("FRONTEND_ORIGINS", "") or "").split(",")
    if origin.strip()
]
LOCALHOST_ORIGIN_REGEX = r"https?://(localhost|127\.0\.0\.1)(:\d+)?"
