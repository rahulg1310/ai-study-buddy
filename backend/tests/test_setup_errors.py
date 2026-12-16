"""Tests for clear error messages, CORS and the health page."""
from sqlalchemy.exc import OperationalError

from app.ai import chat as ai
from app.ai.errors import explain_ai_error
from app.config import _database_url

from .conftest import upload_txt


class FakeGoogleError(Exception):
    pass


def test_ai_errors_are_explained_in_plain_words():
    cases = {
        "401 UNAUTHENTICATED ACCESS_TOKEN_TYPE_UNSUPPORTED": "rejected the Gemini API key",
        "400 API_KEY_INVALID API key not valid": "rejected the Gemini API key",
        "429 RESOURCE_EXHAUSTED You exceeded your current quota": "free Gemini limit",
        "404 NOT_FOUND models/gemini-9 is not found for API version v1beta": "was not found",
        "ConnectError: [Errno 11001] getaddrinfo failed": "can't reach Google Gemini",
        "503 UNAVAILABLE The model is overloaded": "busy",
    }
    for raw, expected in cases.items():
        assert expected in explain_ai_error(FakeGoogleError(raw)), raw


def test_wrapped_errors_are_still_recognised():
    try:
        try:
            raise FakeGoogleError("429 RESOURCE_EXHAUSTED")
        except FakeGoogleError as inner:
            raise RuntimeError("Error embedding content") from inner
    except RuntimeError as outer:
        assert "free Gemini limit" in explain_ai_error(outer)


def test_database_url_is_fixed_for_psycopg3():
    assert _database_url("postgres://u:p@h:5432/db") == "postgresql+psycopg://u:p@h:5432/db"
    assert _database_url("postgresql://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert _database_url("postgresql+psycopg2://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert _database_url("sqlite:///x.db") == "sqlite:///x.db"


def test_any_localhost_port_is_allowed(client):
    for origin in ("http://localhost:5173", "http://localhost:5174", "http://127.0.0.1:5180"):
        res = client.options("/signin", headers={"Origin": origin, "Access-Control-Request-Method": "POST"})
        assert res.status_code == 200, origin
        assert res.headers["access-control-allow-origin"] == origin
    evil = client.options("/signin", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in evil.headers


def test_upload_reports_the_real_gemini_problem(client, user, monkeypatch):
    from app.ai import store

    def quota(*args, **kwargs):
        raise FakeGoogleError("429 RESOURCE_EXHAUSTED quota")

    monkeypatch.setattr(store, "add_chunks", quota)
    res = client.post("/documents", headers=user, files={"file": ("a.txt", b"hello world " * 100, "text/plain")})
    assert res.status_code == 502 and "free Gemini limit" in res.json()["detail"]
    assert client.get("/documents", headers=user).json()["documents"] == []  # nothing half-saved


def test_chat_reports_bad_key(client, user, monkeypatch):
    doc = upload_txt(client, user)

    def bad_key(prompt):
        raise ai.AIError(explain_ai_error(FakeGoogleError("401 UNAUTHENTICATED")))

    monkeypatch.setattr(ai, "call_llm", bad_key)
    res = client.post(f"/documents/{doc['id']}/chat", headers=user, json={"message": "hi"})
    assert res.status_code == 502 and "API key" in res.json()["detail"]


def test_database_outage_gives_clear_503_with_cors(client, user, monkeypatch):
    from app.routers import analytics

    def down(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("server closed the connection unexpectedly"))

    monkeypatch.setattr(analytics, "streaks", down)
    res = client.get("/analytics", headers={**user, "Origin": "http://localhost:5173"})
    assert res.status_code == 503
    assert "database" in res.json()["detail"]
    assert res.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_unexpected_crash_gives_json_500_with_cors(client, user, monkeypatch):
    from app.routers import analytics

    def boom(*args, **kwargs):
        raise ValueError("boom")

    monkeypatch.setattr(analytics, "streaks", boom)
    res = client.get("/analytics", headers={**user, "Origin": "http://localhost:5173"})
    assert res.status_code == 500 and "backend terminal" in res.json()["detail"]
    assert res.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_health_page(client):
    data = client.get("/health").json()
    assert data["database"].startswith("ok")
    assert "gemini_model" in data
