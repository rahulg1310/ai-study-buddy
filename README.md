# Grace — AI Study Buddy

An AI-powered study platform that helps students learn from their own notes instead of just reading them. Upload your study material, chat with your documents, generate flashcards and quizzes, and get a day-by-day study plan for your exam — all in one place.

## Features

| Feature | What it does |
|---|---|
| **Documents** | Upload PDF, DOCX or TXT files (up to 25 MB). Each file is split into chunks and stored in a vector database. |
| **Summaries** | One click gives a structured summary: overview, key concepts, and what to remember for the exam. |
| **Chat** | Ask questions about one document. Answers use only that document and show the page each fact came from. |
| **Flashcards** | AI-generated cards that are saved and reviewed with **spaced repetition** (Leitner boxes: cards you know come back after 1, 3, 7, 14, 30 days). |
| **Quizzes** | Multiple-choice quizzes with explanations. Every attempt is scored on the server and saved. |
| **Study Plan** | Pick your exam date and documents. Grace splits each document into topics and schedules study days, review days and a final review. Missed tasks can be rescheduled in one click. |
| **Analytics** | Study streak, 14-day activity chart, quiz score history, flashcard mastery, per-document progress, and your weakest document. |
| **Profile** | Change your name or password, see your stats, or delete your account and all its data. |
| **Sign in** | Email + password, or Google (a Google account is created automatically on first sign-in). |

## Tech stack

- **Frontend:** React 19, Vite, Tailwind CSS 4, React Router, Axios
- **Backend:** FastAPI, SQLAlchemy, PostgreSQL, JWT auth (bcrypt passwords)
- **AI:** Google Gemini via LangChain, Gemini embeddings, Chroma vector database

## How it works (RAG in short)

```
Upload ──► split into ~800-character chunks ──► embed each chunk ──► store in Chroma
                                                                          │
Question ──► embed question ──► find the 5 closest chunks of THAT document┘
                                         │
                                         ▼
                 Gemini answers using only those chunks (+ last 8 messages)
                 and the page numbers are shown as sources
```

Quizzes, flashcards and summaries use a sample of the stored chunks (capped in size), so large textbooks work too.
The study plan uses the AI only to find topics; the calendar itself is built by normal Python code, so dates are always correct.

## Project structure

```
backend/
  app/
    main.py            app setup, CORS, error handling
    config.py          all settings (read from .env)
    database.py        DB connection + small auto-migration for new columns
    models.py          database tables
    schemas.py         request validation
    auth.py            passwords, JWT tokens, get_current_user
    services.py        shared helpers (ownership checks, deleting data)
    ai/
      chat.py          all Gemini prompts (chat, quiz, flashcards, summary, topics)
      store.py         Chroma vector store
      ingest.py        reading and splitting files
    routers/           API endpoints: auth, profile, documents, chat,
                       flashcards, quizzes, plans, analytics
  tests/               pytest suite (AI and vector store are faked)
frontend/
  src/
    api.js             shared axios instance (base URL, token, errors)
    context/           user, documents, chat and quiz state
    pages/             one file per page
    components/, ui/   reusable pieces
    hooks/             useActiveDocument
```

## Running it locally

### 1. Backend

You need Python 3.11+ and PostgreSQL.

```bash
cd backend
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
```

Create the database (once), for example in `psql`:

```sql
CREATE DATABASE grace;
```

Copy `backend/.env.example` to `backend/.env` and fill it in:

| Variable | Where to get it |
|---|---|
| `DATABASE_URL` | e.g. `postgresql://postgres:yourpassword@localhost:5432/grace` |
| `JWT_SECRET_KEY` | any long random string — `python -c "import secrets; print(secrets.token_hex(32))"` |
| `GOOGLE_API_KEY` | Gemini key from [Google AI Studio](https://aistudio.google.com/apikey) |
| `GOOGLE_CLIENT_ID` | OAuth client ID from Google Cloud Console (only for Google sign-in) |

Start the API:

```bash
uvicorn app.main:app --reload
```

It runs on http://127.0.0.1:8000 and the interactive API docs are at http://127.0.0.1:8000/docs.
Tables are created automatically on startup. If you already had a database from an older version, the new columns and tables are added automatically too — no data is lost.

### Check your setup (do this if anything doesn't work)

With the virtual environment on, in the `backend` folder:

```bash
python check_setup.py
```

It tests your `.env` settings, the packages, the database, Gemini (chat and embeddings), the saved Chroma data, the uploads folder and port 8000, and prints `[OK]` or `[FAIL]` for each, with what to fix. It never prints your keys or passwords.

While the backend is running you can also open http://127.0.0.1:8000/health for a quick status page.

### Common problems

| What you see | What it means | Fix |
|---|---|---|
| "Google rejected the Gemini API key" | The key is wrong, deleted, or an old `AIza…` key | Make a new key at https://aistudio.google.com/apikey, put it in `backend/.env` as `GOOGLE_API_KEY`, restart the backend |
| "The free Gemini limit is used up" | Too many AI requests on the free plan | Wait a minute (or until tomorrow for the daily limit) |
| "Can't reach the database right now" | Supabase can't be reached | Check your internet. Free Supabase projects **can pause after about a week of no use**: open supabase.com/dashboard and click *Restore project*. Some college Wi-Fi blocks port 5432; try a phone hotspot |
| "Cannot reach the server. Is the backend running?" | The frontend can't talk to the backend | Start the backend (`uvicorn app.main:app --reload`) and keep that terminal open |
| `ModuleNotFoundError` when starting | Packages missing or venv not turned on | `venv\Scripts\activate` then `pip install -r requirements.txt` |
| `No module named 'app'` | Started from the wrong folder | `cd backend` first |

### 2. Frontend

You need Node.js 20.19 or newer.

```bash
cd frontend
npm install
```

Copy `frontend/.env.example` to `frontend/.env`:

```
VITE_API_URL=http://127.0.0.1:8000
VITE_GOOGLE_CLIENT_ID=your-google-oauth-client-id
```

```bash
npm run dev
```

Open http://localhost:5173.

### 3. Tests

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest
```

The tests use a temporary SQLite database and fake AI responses, so they need no API key and no PostgreSQL.
To run them on PostgreSQL instead, create an empty database and set `TEST_DATABASE_URL` (for example `postgresql://postgres:yourpassword@localhost:5432/grace_test`) before running `pytest`. The tests delete everything in that database.

## API overview

All routes except sign-up/sign-in need the header `Authorization: Bearer <token>`. Users can only ever see their own data.

| Method | Route | Purpose |
|---|---|---|
| POST | `/signup`, `/signin`, `/google-signin` | Create account / log in (returns a token) |
| GET, PUT, DELETE | `/me` | Profile, update name, delete account |
| PUT | `/me/password` | Change password |
| GET, POST | `/documents` | List / upload documents |
| DELETE | `/documents/{id}` | Delete a document and everything linked to it |
| GET, POST | `/documents/{id}/summary` | Get (or regenerate) the summary |
| GET, POST, DELETE | `/documents/{id}/chat` | Chat history / ask / clear |
| GET, POST | `/documents/{id}/flashcards` | List / generate flashcards |
| POST | `/flashcards/{id}/review` | Record "knew it" / "still learning" |
| GET, POST | `/documents/{id}/quizzes` | List / generate quizzes |
| POST | `/quizzes/{id}/attempts` | Submit answers, get the score |
| GET, POST | `/plans` | List / create study plans |
| GET, DELETE | `/plans/{id}` | Plan with all tasks / delete |
| POST | `/plans/{id}/reschedule` | Move missed tasks to the remaining days |
| PATCH | `/study-tasks/{id}` | Tick a task done / not done |
| GET | `/analytics` | Streak, activity, scores, per-document progress |

## Author

Rahul Ganesan — [@rahulg1310](https://github.com/rahulg1310)
