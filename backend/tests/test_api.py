from datetime import date, timedelta

from app.ai import chat as ai
from app.ai.chat import AIError, parse_json
from app.routers.plans import build_schedule

from .conftest import make_user, upload_txt

TODAY = date.today()


# ------------------------------------------------------------ auth

def test_signup_signin_and_bad_password(client):
    make_user(client)
    ok = client.post("/signin", json={"email": "RAHUL@example.com", "password": "password123"})
    assert ok.status_code == 200 and ok.json()["token"]
    bad = client.post("/signin", json={"email": "rahul@example.com", "password": "wrong-pass"})
    assert bad.status_code == 401
    missing = client.post("/signin", json={"email": "nobody@example.com", "password": "password123"})
    assert missing.status_code == 401
    assert bad.json()["detail"] == missing.json()["detail"]  # no email enumeration


def test_signup_validation(client):
    assert client.post("/signup", json={"name": "A", "email": "not-an-email", "password": "password123"}).status_code == 422
    assert client.post("/signup", json={"name": "A", "email": "a@b.com", "password": "short"}).status_code == 422
    make_user(client, email="a@b.com")
    dup = client.post("/signup", json={"name": "A", "email": "a@b.com", "password": "password123"})
    assert dup.status_code == 400


def test_bad_or_missing_token_is_401_not_500(client):
    assert client.get("/documents").status_code == 401
    assert client.get("/documents", headers={"Authorization": "Bearer garbage"}).status_code == 401
    assert client.post("/documents/1/quizzes").status_code == 401
    assert client.post("/documents/1/flashcards").status_code == 401


# ------------------------------------------------------------ documents

def test_upload_list_and_reject_bad_files(client, user, fake_store):
    doc = upload_txt(client, user)
    assert doc["status"] == "Uploaded" and doc["pages"] == 1
    assert len(fake_store.chunks) > 0
    assert client.get("/documents", headers=user).json()["documents"][0]["id"] == doc["id"]

    exe = client.post("/documents", headers=user, files={"file": ("virus.exe", b"x", "application/octet-stream")})
    assert exe.status_code == 400
    empty = client.post("/documents", headers=user, files={"file": ("empty.txt", b"   ", "text/plain")})
    assert empty.status_code == 422
    assert len(client.get("/documents", headers=user).json()["documents"]) == 1


def test_users_cannot_touch_each_others_documents(client):
    alice = make_user(client, email="alice@example.com")
    bob = make_user(client, email="bob@example.com")
    doc = upload_txt(client, alice)
    quiz = client.post(f"/documents/{doc['id']}/quizzes", headers=alice).json()
    for method, url in [
        ("get", f"/documents/{doc['id']}/chat"),
        ("get", f"/documents/{doc['id']}/quizzes"),
        ("post", f"/documents/{doc['id']}/quizzes"),
        ("get", f"/documents/{doc['id']}/flashcards"),
        ("post", f"/documents/{doc['id']}/flashcards"),
        ("get", f"/documents/{doc['id']}/summary"),
        ("delete", f"/documents/{doc['id']}"),
        ("delete", f"/quizzes/{quiz['id']}"),
    ]:
        assert getattr(client, method)(url, headers=bob).status_code == 404, url
    assert client.post(f"/quizzes/{quiz['id']}/attempts", headers=bob, json={"answers": [0] * 5}).status_code == 404


def test_delete_document_with_everything_attached(client, user, fake_store):
    doc = upload_txt(client, user)
    doc_id = doc["id"]
    client.post(f"/documents/{doc_id}/chat", headers=user, json={"message": "hi"})
    quiz = client.post(f"/documents/{doc_id}/quizzes", headers=user).json()
    client.post(f"/quizzes/{quiz['id']}/attempts", headers=user, json={"answers": [0, 1, 2, 3, 0]})
    card = client.post(f"/documents/{doc_id}/flashcards", headers=user).json()[0]
    client.post(f"/flashcards/{card['id']}/review", headers=user, json={"known": True})
    client.post("/plans", headers=user, json={"exam_date": str(TODAY + timedelta(days=5)), "document_ids": [doc_id], "start_date": str(TODAY)})

    res = client.delete(f"/documents/{doc_id}", headers=user)
    assert res.status_code == 200, res.text
    assert fake_store.chunks == {}
    assert client.get("/documents", headers=user).json()["documents"] == []
    assert client.get("/plans", headers=user).status_code == 200


def test_summary_is_generated_once_then_cached(client, user, fake_ai):
    doc = upload_txt(client, user)
    first = client.get(f"/documents/{doc['id']}/summary", headers=user).json()
    second = client.get(f"/documents/{doc['id']}/summary", headers=user).json()
    assert first == second and "Overview" in first["summary"]
    assert fake_ai["summary"] == 1
    client.post(f"/documents/{doc['id']}/summary", headers=user)
    assert fake_ai["summary"] == 2


# ------------------------------------------------------------ chat

def test_chat_saves_history_and_sources(client, user):
    doc = upload_txt(client, user)
    res = client.post(f"/documents/{doc['id']}/chat", headers=user, json={"message": "What is photosynthesis?"})
    assert res.status_code == 200
    body = res.json()
    assert "Photosynthesis" in body["answer"]
    assert body["sources"] and "snippet" in body["sources"][0]
    history = client.get(f"/documents/{doc['id']}/chat", headers=user).json()
    assert [m["role"] for m in history] == ["user", "assistant"]
    assert history[1]["sources"] == body["sources"]
    assert client.delete(f"/documents/{doc['id']}/chat", headers=user).status_code == 200
    assert client.get(f"/documents/{doc['id']}/chat", headers=user).json() == []


def test_ai_failure_becomes_502(client, user, monkeypatch):
    doc = upload_txt(client, user)

    def broken(*args, **kwargs):
        raise AIError("The AI service is not responding right now. Please try again.")

    monkeypatch.setattr(ai, "generate_quiz", broken)
    res = client.post(f"/documents/{doc['id']}/quizzes", headers=user)
    assert res.status_code == 502
    assert "try again" in res.json()["detail"]


# ------------------------------------------------------------ flashcards

def test_flashcards_are_saved_and_spaced(client, user):
    doc = upload_txt(client, user)
    cards = client.post(f"/documents/{doc['id']}/flashcards", headers=user, json={"count": 3}).json()
    assert len(cards) == 3 and all(c["status"] == "new" and c["due"] for c in cards)
    more = client.post(f"/documents/{doc['id']}/flashcards", headers=user).json()
    assert more[0]["question"] == "Card 3?"  # AI was told about the existing 3
    assert len(client.get(f"/documents/{doc['id']}/flashcards", headers=user).json()) == 8

    card_id = cards[0]["id"]
    r1 = client.post(f"/flashcards/{card_id}/review", headers=user, json={"known": True}).json()
    assert r1["box"] == 1 and not r1["due"] and r1["status"] == "learning"
    r2 = client.post(f"/flashcards/{card_id}/review", headers=user, json={"known": True}).json()
    assert r2["box"] == 2 and r2["status"] == "known"
    r3 = client.post(f"/flashcards/{card_id}/review", headers=user, json={"known": False}).json()
    assert r3["box"] == 0 and r3["due"]
    assert client.delete(f"/flashcards/{card_id}", headers=user).status_code == 200


# ------------------------------------------------------------ quizzes

def test_quiz_attempt_is_scored_on_server(client, user):
    doc = upload_txt(client, user)
    quiz = client.post(f"/documents/{doc['id']}/quizzes", headers=user).json()
    assert quiz["title"].endswith("Quick Check") and len(quiz["questions"]) == 5
    correct = [q["correct_answer"] for q in quiz["questions"]]
    answers = correct[:3] + [(correct[3] + 1) % 4, None]
    attempt = client.post(f"/quizzes/{quiz['id']}/attempts", headers=user, json={"answers": answers}).json()
    assert attempt["score"] == 3 and attempt["total"] == 5 and attempt["percentage"] == 60

    wrong_len = client.post(f"/quizzes/{quiz['id']}/attempts", headers=user, json={"answers": [0]})
    assert wrong_len.status_code == 400

    listed = client.get(f"/documents/{doc['id']}/quizzes", headers=user).json()
    assert listed[0]["attempt_count"] == 1 and listed[0]["best_score"]["percentage"] == 60
    second = client.post(f"/documents/{doc['id']}/quizzes", headers=user).json()
    assert second["title"].endswith("Quiz 2")


# ------------------------------------------------------------ study plans

def test_build_schedule_shape():
    topics = [(1, "Bio", [{"title": f"B{i}"} for i in range(3)]), (2, "Chem", [{"title": f"C{i}"} for i in range(3)])]
    tasks = build_schedule(topics, TODAY, TODAY + timedelta(days=9), 60)
    dates = sorted({t["date"] for t in tasks})
    assert dates[0] == TODAY and dates[-1] == TODAY + timedelta(days=8)  # nothing on exam day
    assert len(dates) == 9  # every day has something
    studied = [t["title"] for t in tasks if t["task_type"] == "study"]
    assert studied == [f"Study: B{i}" for i in range(3)] + [f"Study: C{i}" for i in range(3)]
    assert all(t["task_type"] in {"review", "quiz", "flashcards"} for t in tasks if t["date"] == dates[-1])
    assert any(t["task_type"] == "quiz" for t in tasks if t["date"] == TODAY + timedelta(days=3))


def test_build_schedule_short_and_long():
    one_topic = [(1, "Bio", [{"title": "Only"}])]
    assert {t["date"] for t in build_schedule(one_topic, TODAY, TODAY + timedelta(days=1), 60)} == {TODAY}
    long = build_schedule(one_topic, TODAY, TODAY + timedelta(days=30), 60)
    assert len({t["date"] for t in long}) == 30


def test_create_plan_complete_tasks_and_reschedule(client, user):
    doc = upload_txt(client, user)
    start = TODAY - timedelta(days=3)  # pretend the plan was made 3 days ago
    res = client.post("/plans", headers=user, json={
        "exam_date": str(TODAY + timedelta(days=7)), "start_date": str(start),
        "document_ids": [doc["id"]], "minutes_per_day": 90, "title": "Biology final",
    })
    assert res.status_code == 200, res.text
    plan = res.json()
    assert plan["title"] == "Biology final" and plan["total_tasks"] > 0

    first = plan["tasks"][0]
    done = client.patch(f"/study-tasks/{first['id']}", headers=user, json={"completed": True}).json()
    assert done["completed"]

    fetched = client.get(f"/plans/{plan['id']}?today={TODAY}", headers=user).json()
    assert fetched["completed_tasks"] == 1 and fetched["overdue_tasks"] > 0

    moved = client.post(f"/plans/{plan['id']}/reschedule", headers=user, json={"today": str(TODAY)}).json()
    assert moved["overdue_tasks"] == 0
    assert all(t["completed"] or date.fromisoformat(t["date"]) >= TODAY for t in moved["tasks"])

    assert client.delete(f"/plans/{plan['id']}", headers=user).status_code == 200
    assert client.get("/plans", headers=user).json() == []


def test_plan_validation(client, user):
    doc = upload_txt(client, user)
    past = client.post("/plans", headers=user, json={"exam_date": str(TODAY), "start_date": str(TODAY), "document_ids": [doc["id"]]})
    assert past.status_code == 400
    other = client.post("/plans", headers=user, json={"exam_date": str(TODAY + timedelta(days=3)), "document_ids": [999]})
    assert other.status_code == 404


def test_plan_falls_back_to_page_ranges_when_ai_fails(client, user, monkeypatch):
    doc = upload_txt(client, user)

    def broken(*a, **k):
        raise AIError("down")

    monkeypatch.setattr(ai, "extract_topics", broken)
    plan = client.post("/plans", headers=user, json={"exam_date": str(TODAY + timedelta(days=4)), "start_date": str(TODAY), "document_ids": [doc["id"]]}).json()
    assert any("part" in t["title"] or "pages" in t["title"] for t in plan["tasks"])


# ------------------------------------------------------------ analytics & profile

def test_analytics(client, user):
    doc = upload_txt(client, user)
    quiz = client.post(f"/documents/{doc['id']}/quizzes", headers=user).json()
    correct = [q["correct_answer"] for q in quiz["questions"]]
    client.post(f"/quizzes/{quiz['id']}/attempts", headers=user, json={"answers": correct})
    card = client.post(f"/documents/{doc['id']}/flashcards", headers=user).json()[0]
    client.post(f"/flashcards/{card['id']}/review", headers=user, json={"known": True})
    client.post(f"/documents/{doc['id']}/chat", headers=user, json={"message": "hi"})

    data = client.get(f"/analytics?today={TODAY}", headers=user).json()
    assert data["totals"]["average_score"] == 100
    assert data["totals"]["cards_reviewed"] == 1 and data["totals"]["questions_asked"] == 1
    assert data["streak"]["current"] >= 1
    assert len(data["activity"]) == 14
    assert data["per_document"][0]["quiz_attempts"] == 1
    assert data["weakest_document"]["document_id"] == doc["id"]


def test_profile_update_password_and_delete(client, user):
    me = client.get("/me", headers=user).json()
    assert me["email"] == "rahul@example.com" and me["stats"]["documents"] == 0
    assert client.put("/me", headers=user, json={"name": "Rahul G"}).json()["name"] == "Rahul G"

    wrong = client.put("/me/password", headers=user, json={"current_password": "nope", "new_password": "newpassword1"})
    assert wrong.status_code == 400
    ok = client.put("/me/password", headers=user, json={"current_password": "password123", "new_password": "newpassword1"})
    assert ok.status_code == 200
    assert client.post("/signin", json={"email": "rahul@example.com", "password": "newpassword1"}).status_code == 200

    upload_txt(client, user)
    assert client.request("DELETE", "/me", headers=user, json={"confirm": "nope"}).status_code == 400
    assert client.request("DELETE", "/me", headers=user, json={"confirm": "DELETE"}).status_code == 200
    assert client.get("/me", headers=user).status_code == 401


def test_google_signin_creates_account(client, monkeypatch):
    from app.routers import auth as auth_router

    monkeypatch.setattr(auth_router, "get_google_user", lambda token: {"email": "New@Gmail.com", "name": "New Person", "email_verified": True})
    res = client.post("/google-signin", json={"credentials": "x"})
    assert res.status_code == 200
    assert res.json()["user"]["email"] == "new@gmail.com"
    headers = {"Authorization": f"Bearer {res.json()['token']}"}
    # Google users can set a password without knowing the random one
    assert client.put("/me/password", headers=headers, json={"new_password": "mypassword1"}).status_code == 200

    monkeypatch.setattr(auth_router, "get_google_user", lambda token: None)
    assert client.post("/google-signin", json={"credentials": "bad"}).status_code == 401


# ------------------------------------------------------------ AI helpers

def test_parse_json_handles_messy_model_output():
    assert parse_json('```json\n[{"a": 1}]\n```') == [{"a": 1}]
    assert parse_json('Sure! Here you go:\n[{"a": 1}]\nHope it helps') == [{"a": 1}]
    try:
        parse_json("no json here")
        assert False, "should raise"
    except AIError:
        pass


def test_quiz_validation_drops_broken_questions(monkeypatch):
    raw = '[{"question": "ok?", "options": ["a","b","c","d"], "correct_answer": "2", "explanation": "x"},' \
          ' {"question": "bad", "options": ["a"], "correct_answer": 0}]'
    monkeypatch.setattr(ai, "call_llm", lambda prompt: raw)
    questions = ai.generate_quiz("text", [])
    assert len(questions) == 1 and questions[0]["correct_answer"] == 2
