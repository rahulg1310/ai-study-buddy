"""
Test setup. Runs against a throwaway SQLite database, and replaces the
vector store and Gemini with fakes, so no API key or Postgres is needed.

Run with:   cd backend && python -m pytest
"""
import os
import shutil
import sys
from pathlib import Path

import pytest

TMP = Path(__file__).parent / ".tmp"
shutil.rmtree(TMP, ignore_errors=True)
TMP.mkdir()
# SQLite by default. To run the tests on PostgreSQL instead, set TEST_DATABASE_URL
# to an EMPTY test database (the tests drop and recreate all tables in it).
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{TMP / 'test.db'}"
os.environ["UPLOAD_FOLDER"] = str(TMP / "uploads")
os.environ["JWT_SECRET_KEY"] = "test-secret"
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import event  # noqa: E402

from app.database import engine  # noqa: E402


# Make SQLite enforce foreign keys like Postgres does, so delete bugs show up
if engine.dialect.name == "sqlite":
    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_connection, _):
        dbapi_connection.execute("PRAGMA foreign_keys=ON")


from fastapi.testclient import TestClient  # noqa: E402
from langchain_core.documents import Document  # noqa: E402

from app.ai import chat as ai  # noqa: E402
from app.ai import store  # noqa: E402
from app.database import Base  # noqa: E402
from app.main import app  # noqa: E402


class FakeStore:
    def __init__(self):
        self.chunks = {}  # id -> Document

    def add_chunks(self, chunks, ids):
        for chunk, chunk_id in zip(chunks, ids):
            self.chunks[chunk_id] = chunk

    def delete_chunks(self, ids):
        for chunk_id in ids:
            self.chunks.pop(chunk_id, None)

    def get_document_chunks(self, document_id):
        return [(c.page_content, c.metadata) for c in self.chunks.values()
                if c.metadata.get("document_id") == document_id]

    def search(self, question, document_id, k=5):
        return [c for c in self.chunks.values() if c.metadata.get("document_id") == document_id][:k]


@pytest.fixture()
def fake_store(monkeypatch):
    fake = FakeStore()
    for name in ("add_chunks", "delete_chunks", "get_document_chunks", "search"):
        monkeypatch.setattr(store, name, getattr(fake, name))
    return fake


@pytest.fixture()
def fake_ai(monkeypatch):
    """Gemini replaced by simple predictable answers."""
    calls = {"summary": 0, "quiz": 0}

    def generate_summary(text, title):
        calls["summary"] += 1
        return f"## Overview\nSummary of {title}"

    def generate_quiz(text, existing_questions=None, count=5):
        calls["quiz"] += 1
        n = calls["quiz"]
        return [
            {"question": f"Q{n}-{i}?", "options": ["a", "b", "c", "d"], "correct_answer": i % 4, "explanation": "because"}
            for i in range(5)
        ]

    def generate_flashcards(text, existing_questions, count=5):
        start = len(existing_questions)
        return [{"question": f"Card {start + i}?", "answer": f"Answer {start + i}"} for i in range(count)]

    def extract_topics(text, title, max_topics=8):
        return [{"title": f"{title} topic {i + 1}", "description": "learn it"} for i in range(max_topics)]

    monkeypatch.setattr(ai, "generate_summary", generate_summary)
    monkeypatch.setattr(ai, "generate_quiz", generate_quiz)
    monkeypatch.setattr(ai, "generate_flashcards", generate_flashcards)
    monkeypatch.setattr(ai, "extract_topics", extract_topics)
    monkeypatch.setattr(ai, "call_llm", lambda prompt: "Photosynthesis makes sugar (page 1).")
    return calls


@pytest.fixture()
def client(fake_store, fake_ai):
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as test_client:
        yield test_client


def make_user(client, email="rahul@example.com", name="Rahul"):
    res = client.post("/signup", json={"name": name, "email": email, "password": "password123"})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['token']}"}


def upload_txt(client, headers, name="notes.txt", text=None):
    text = text or ("Photosynthesis turns light into chemical energy. " * 60)
    res = client.post("/documents", headers=headers, files={"file": (name, text.encode(), "text/plain")})
    assert res.status_code == 200, res.text
    return res.json()


@pytest.fixture()
def user(client):
    return make_user(client)


def pytest_sessionfinish(session, exitstatus):
    engine.dispose()
    shutil.rmtree(TMP, ignore_errors=True)
