import sys
import traceback

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from starlette.middleware.base import BaseHTTPMiddleware

from app import models  # noqa: F401  (registers all tables with Base)
from app.ai.chat import AIError
from app.config import (
    CHROMA_DIR,
    DATABASE_URL,
    EMBEDDING_MODEL,
    FRONTEND_ORIGINS,
    GEMINI_MODEL,
    GOOGLE_API_KEY,
    LOCALHOST_ORIGIN_REGEX,
    UPLOAD_FOLDER,
)
from app.database import Base, engine, run_light_migrations
from app.routers import analytics, auth, chat, documents, flashcards, plans, profile, quizzes


def _database_host():
    return engine.url.host or engine.url.database or "the database"


# ---- create / upgrade tables ------------------------------------------------
try:
    Base.metadata.create_all(bind=engine)
    run_light_migrations()
except OperationalError as e:
    print(
        "\n" + "=" * 70 +
        f"\n  Could not connect to the database at {_database_host()}.\n"
        "  Check DATABASE_URL in backend/.env, your internet connection, and\n"
        "  that the Supabase project is not paused (supabase.com/dashboard).\n"
        "  Run  python check_setup.py  for a full check.\n" +
        "=" * 70 + "\n",
        file=sys.stderr,
    )
    raise SystemExit(f"Database connection failed: {e.orig if hasattr(e, 'orig') else e}") from None


app = FastAPI(title="Grace — AI Study Buddy API")


# ---- errors -------------------------------------------------------------------

class CatchErrorsMiddleware(BaseHTTPMiddleware):
    """
    Turns any unexpected crash into a JSON error.

    It is added BEFORE CORSMiddleware, so CORS wraps it and the error still gets
    CORS headers. Without that, the browser hides the real error and the
    frontend can only say "Cannot reach the server".
    """

    async def dispatch(self, request: Request, call_next):
        try:
            return await call_next(request)
        except OperationalError as e:
            print(f"\n[Database error] {e.orig if hasattr(e, 'orig') else e}\n")
            return JSONResponse(
                status_code=503,
                content={"detail": "Can't reach the database right now. Check your internet connection "
                                   "and that your Supabase project is running, then try again."},
            )
        except SQLAlchemyError:
            traceback.print_exc()
            return JSONResponse(status_code=500, content={"detail": "A database error happened. "
                                                                    "Check the backend terminal for details."})
        except Exception:
            traceback.print_exc()
            return JSONResponse(status_code=500, content={"detail": "Something went wrong on the server. "
                                                                    "Check the backend terminal for details."})


app.add_middleware(CatchErrorsMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_origin_regex=LOCALHOST_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AIError)
def handle_ai_error(request: Request, exc: AIError):
    # Any AI failure becomes a clear message instead of a 500 crash
    return JSONResponse(status_code=502, content={"detail": str(exc)})


app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(flashcards.router)
app.include_router(quizzes.router)
app.include_router(plans.router)
app.include_router(analytics.router)


@app.get("/")
def home():
    return {"message": "Grace API is running", "health_check": "/health"}


@app.get("/health")
def health():
    """Quick status page: open http://127.0.0.1:8000/health in the browser."""
    status = {}
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        status["database"] = f"ok ({engine.dialect.name}, {_database_host()})"
    except Exception as e:
        status["database"] = f"ERROR: {type(e).__name__}"
    status["gemini_api_key"] = "set" if GOOGLE_API_KEY else "MISSING — add GOOGLE_API_KEY to backend/.env"
    status["gemini_model"] = GEMINI_MODEL
    status["embedding_model"] = EMBEDDING_MODEL
    status["uploads_folder"] = str(UPLOAD_FOLDER)
    status["chroma_folder"] = f"{CHROMA_DIR} ({'exists' if CHROMA_DIR.exists() else 'will be created'})"
    status["database_driver"] = DATABASE_URL.split("://")[0]
    status["note"] = "This page does not call Gemini. Run  python check_setup.py  to test the AI too."
    return status
