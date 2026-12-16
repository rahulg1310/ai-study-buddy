"""
Grace setup checker.

Run it from the backend folder, with the virtual environment turned on:

    cd backend
    venv\\Scripts\\activate          (Windows)
    python check_setup.py

It tests every part the app needs (settings, packages, database, Gemini,
embeddings, Chroma, folders, port) and tells you in plain words what to fix.
Your keys and passwords are never printed.
"""
import importlib
import socket
import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

results = []  # (status, title, message)


def report(status, title, message=""):
    results.append((status, title, message))
    print(f"[{status:4}] {title}")
    if message:
        for line in message.splitlines():
            print(f"         {line}")


def section(name):
    print(f"\n--- {name} " + "-" * max(0, 60 - len(name)))


# 1. Python and packages ------------------------------------------------------
section("Python and packages")
if sys.version_info < (3, 11):
    report("FAIL", f"Python {sys.version.split()[0]}", "Use Python 3.11 or newer.")
else:
    report("OK", f"Python {sys.version.split()[0]}")

in_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix)
if not in_venv:
    report("WARN", "Virtual environment is not turned on",
           "Run  venv\\Scripts\\activate  (Windows) first, then run this script again.")

missing = []
for module, package in [("fastapi", "fastapi"), ("uvicorn", "uvicorn"), ("sqlalchemy", "SQLAlchemy"),
                        ("psycopg", "psycopg[binary]"), ("jose", "python-jose"), ("bcrypt", "bcrypt"),
                        ("dotenv", "python-dotenv"), ("email_validator", "pydantic[email]"),
                        ("multipart", "python-multipart"), ("langchain_google_genai", "langchain-google-genai"),
                        ("langchain_chroma", "langchain-chroma"), ("chromadb", "chromadb"),
                        ("langchain_community", "langchain-community"), ("pypdf", "pypdf"), ("docx2txt", "docx2txt")]:
    try:
        importlib.import_module(module)
    except Exception:
        missing.append(package)
if missing:
    report("FAIL", "Some packages are missing: " + ", ".join(missing),
           "Run:  pip install -r requirements.txt")
    print("\nFix the packages first, then run this script again.")
    sys.exit(1)
report("OK", "All required packages are installed")


# 2. Settings in backend/.env ------------------------------------------------------
section("Settings (backend/.env)")
env_file = BACKEND_DIR / ".env"
if not env_file.exists():
    report("FAIL", "backend/.env not found",
           "Copy backend/.env.example to backend/.env and fill in the values.")
else:
    report("OK", "backend/.env found")

from app import config  # noqa: E402  (reads backend/.env)

if not config.DATABASE_URL or config.DATABASE_URL.startswith("sqlite"):
    report("WARN", "DATABASE_URL is not set — using a local SQLite file (grace.db)",
           "That works for testing, but your real data is in Supabase/PostgreSQL.")
else:
    report("OK", f"DATABASE_URL is set (host: {config.DATABASE_URL.split('@')[-1].split('/')[0]})")

if config.JWT_SECRET_KEY in (None, "", "change-me-in-env"):
    report("WARN", "JWT_SECRET_KEY is not set", "Add any long random text as JWT_SECRET_KEY.")
else:
    report("OK", "JWT_SECRET_KEY is set")

key = config.GOOGLE_API_KEY or ""
if not key:
    report("FAIL", "GOOGLE_API_KEY is missing", "Create a key at https://aistudio.google.com/apikey")
elif key.startswith("AIza"):
    report("WARN", "GOOGLE_API_KEY is an old 'AIza' key",
           "Google stopped accepting these. If the Gemini test below fails, create a new key in AI Studio.")
else:
    report("OK", f"GOOGLE_API_KEY is set (starts with '{key[:3]}', {len(key)} characters)")

if config.GOOGLE_CLIENT_ID:
    report("OK", "GOOGLE_CLIENT_ID is set (for 'Sign in with Google')")
else:
    report("WARN", "GOOGLE_CLIENT_ID is not set", "Only 'Sign in with Google' needs it; email login still works.")

report("OK", f"Gemini model: {config.GEMINI_MODEL}   embedding model: {config.EMBEDDING_MODEL}")


# 3. Database -------------------------------------------------------------------
section("Database")
try:
    from sqlalchemy import inspect, text

    from app.database import engine

    start = time.time()
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    tables = inspect(engine).get_table_names()
    report("OK", f"Connected to the database in {time.time() - start:.1f}s ({len(tables)} tables)")
    if "users" in tables:
        with engine.connect() as conn:
            users = conn.execute(text("SELECT COUNT(*) FROM users")).scalar()
            docs = conn.execute(text("SELECT COUNT(*) FROM documents")).scalar() if "documents" in tables else 0
        report("OK", f"Found {users} users and {docs} documents")
    else:
        report("OK", "Database is empty — the tables are created when the backend starts")
except Exception as e:
    msg = str(getattr(e, "orig", e)).strip().splitlines()[0][:200]
    low = msg.lower()
    if "password authentication failed" in low:
        hint = "The database password in DATABASE_URL is wrong. Copy the connection string again from Supabase."
    elif "could not translate host name" in low or "getaddrinfo" in low or "name or service not known" in low:
        hint = "The database host name can't be found. Check DATABASE_URL and your internet connection."
    elif "timeout" in low or "timed out" in low:
        hint = ("The database didn't answer. Your Supabase project may be PAUSED — open "
                "supabase.com/dashboard and click 'Restore project'. Also check your internet / college Wi-Fi "
                "(some networks block port 5432; try a phone hotspot).")
    elif "connection refused" in low:
        hint = ("Nothing answered at that address. Check the host and port in DATABASE_URL "
                "(Supabase uses port 5432 or 6543).")
    elif "tenant or user not found" in low:
        hint = "The Supabase user name in DATABASE_URL is wrong (it should look like postgres.<project-id>)."
    elif "does not exist" in low:
        hint = "The database name in DATABASE_URL does not exist."
    else:
        hint = "Check DATABASE_URL in backend/.env."
    report("FAIL", "Could not connect to the database", f"{msg}\n{hint}")


# 4. Gemini (chat model) ------------------------------------------------------------
section("Gemini AI")
from app.ai.errors import explain_ai_error  # noqa: E402

if key:
    try:
        from app.ai.chat import get_llm

        start = time.time()
        reply = get_llm().invoke("Reply with just the word OK.")
        text_reply = reply.text if isinstance(reply.text, str) else str(reply.content)
        report("OK", f"Gemini chat model answered in {time.time() - start:.1f}s: {text_reply.strip()[:40]!r}")
    except Exception as e:
        report("FAIL", "Gemini chat model failed", f"{str(e).splitlines()[0][:200]}\n{explain_ai_error(e)}")

    try:
        from app.ai.store import get_vector_store

        start = time.time()
        vector = get_vector_store().embeddings.embed_query("hello")
        if len(vector) == config.EMBEDDING_DIMENSIONS:
            report("OK", f"Gemini embeddings work ({len(vector)} numbers) in {time.time() - start:.1f}s")
        else:
            report("FAIL", f"Embeddings have {len(vector)} numbers, expected {config.EMBEDDING_DIMENSIONS}",
                   "Set EMBEDDING_DIMENSIONS to match, or delete chroma_db and upload your documents again.")
    except Exception as e:
        report("FAIL", "Gemini embeddings failed (needed for upload and chat)",
               f"{str(e).splitlines()[0][:200]}\n{explain_ai_error(e)}")
else:
    report("SKIP", "Gemini tests skipped (no API key)")


# 5. Chroma (saved document chunks) ------------------------------------------------
section("Chroma (saved document chunks)")
try:
    import chromadb

    client = chromadb.PersistentClient(path=str(config.CHROMA_DIR))
    names = [c.name if hasattr(c, "name") else c for c in client.list_collections()]
    if "documents" in names:
        collection = client.get_collection("documents")
        count = collection.count()
        report("OK", f"Chroma opened: {count} saved chunks in {config.CHROMA_DIR}")
        if count:
            sample = collection.get(limit=1, include=["embeddings"])
            dims = len(sample["embeddings"][0])
            if dims != config.EMBEDDING_DIMENSIONS:
                report("FAIL", f"Saved chunks have {dims} numbers but the app makes {config.EMBEDDING_DIMENSIONS}",
                       f"Set EMBEDDING_DIMENSIONS={dims} in backend/.env.")
    else:
        report("OK", f"Chroma folder is ready (no documents uploaded yet): {config.CHROMA_DIR}")
except Exception as e:
    report("FAIL", "Could not open the Chroma folder",
           f"{str(e).splitlines()[0][:200]}\nIf this keeps failing, stop the backend, rename chroma_db to "
           "chroma_db_old and upload your documents again.")


# 6. Folders and port --------------------------------------------------------------
section("Folders and port")
try:
    config.UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
    probe = config.UPLOAD_FOLDER / ".write_test"
    probe.write_text("ok")
    probe.unlink()
    report("OK", f"Uploads folder is writable: {config.UPLOAD_FOLDER}")
except Exception as e:
    report("FAIL", "Cannot write to the uploads folder", str(e))

with socket.socket() as s:
    s.settimeout(1)
    in_use = s.connect_ex(("127.0.0.1", 8000)) == 0
if in_use:
    report("WARN", "Something is already running on port 8000",
           "If it's an old backend, close that terminal (Ctrl+C) before starting a new one.\n"
           "Or start on another port:  uvicorn app.main:app --reload --port 8001\n"
           "  (then set VITE_API_URL=http://127.0.0.1:8001 in frontend/.env)")
else:
    report("OK", "Port 8000 is free")

frontend_env = BACKEND_DIR.parent / "frontend" / ".env"
if not frontend_env.exists():
    report("WARN", "frontend/.env not found", "Copy frontend/.env.example to frontend/.env.")
if not (BACKEND_DIR.parent / "frontend" / "node_modules").exists():
    report("WARN", "frontend/node_modules not found", "In the frontend folder run:  npm install")


# Summary --------------------------------------------------------------------------
fails = [r for r in results if r[0] == "FAIL"]
warns = [r for r in results if r[0] == "WARN"]
print("\n" + "=" * 64)
if fails:
    print(f" {len(fails)} problem(s) found. Fix the [FAIL] lines above, then run this again.")
else:
    print(" Everything the backend needs is working!")
    print(" Start it with:   uvicorn app.main:app --reload")
if warns:
    print(f" ({len(warns)} warning(s) — read the [WARN] lines; they may be fine.)")
print("=" * 64)
sys.exit(1 if fails else 0)
