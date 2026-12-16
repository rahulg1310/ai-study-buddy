"""
Study plans.

How a plan is built:
1. The AI splits each chosen document into topics (in reading order).
2. Plain Python (build_schedule) spreads those topics over the days until
   the exam. The AI never picks dates, so the calendar is always correct.

   Example: exam in 9 days, 2 documents with 3 topics each
     day 1-3  -> study topics + make flashcards
     day 4    -> review day: quiz + due flashcards
     day 5-7  -> study the remaining topics
     day 8    -> review day
     day 9    -> final review (summaries + retake weakest quiz)
"""
import math
from typing import Optional
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.ai import chat as ai
from app.ai.chat import AIError
from app.auth import get_current_user
from app.database import get_db
from app.models import Documents, StudyPlan, StudyTask, User, utcnow
from app.schemas import RescheduleRequest, StudyPlanRequest, TaskUpdateRequest
from app.services import document_study_text

router = APIRouter(tags=["study plans"])

MAX_PLAN_DAYS = 120


# ------------------------------------------------------------ scheduling

def _split_minutes(tasks, minutes_per_day):
    if not tasks:
        return
    each = max(10, int(round(minutes_per_day / len(tasks) / 5) * 5))
    for task in tasks:
        task["minutes"] = each


def build_schedule(doc_topics, start: date, exam: date, minutes_per_day: int):
    """
    doc_topics: list of (document_id, document_title, [topic dicts]) in order.
    Returns a list of task dicts (date, title, description, task_type, document_id, minutes).
    """
    days = [start + timedelta(days=i) for i in range((exam - start).days)]
    n = len(days)
    if n == 0:
        return []

    final_day = n - 1 if n >= 3 else None
    review_days = {i for i in range(3, n, 4) if i != final_day} if n >= 6 else set()
    learning_days = [i for i in range(n) if i != final_day and i not in review_days]

    flat_topics = [(doc_id, title, topic) for doc_id, title, topics in doc_topics for topic in topics]
    by_day = {i: [] for i in learning_days}
    for index, item in enumerate(flat_topics):
        slot = learning_days[min(len(learning_days) - 1, index * len(learning_days) // len(flat_topics))]
        by_day[slot].append(item)

    doc_titles = {doc_id: title for doc_id, title, _ in doc_topics}
    all_tasks = []
    studied = []            # documents studied so far, in order
    since_last_review = []  # documents studied since the last review day
    practice_turn = 0

    for i, day in enumerate(days):
        tasks = []
        if i == final_day:
            for doc_id, title in doc_titles.items():
                tasks.append(dict(task_type="review", document_id=doc_id,
                                  title=f"Final review: read the summary of {title}",
                                  description="Skim the summary and the key terms one last time."))
            tasks.append(dict(task_type="quiz", document_id=None,
                              title="Retake a quiz on your weakest document",
                              description="Check Analytics to see which document has your lowest score."))
            tasks.append(dict(task_type="flashcards", document_id=None,
                              title="Review all flashcards that are due",
                              description="A last pass over the cards you still find hard."))
        elif i in review_days:
            for doc_id in (since_last_review or studied):
                tasks.append(dict(task_type="quiz", document_id=doc_id,
                                  title=f"Take a quiz on {doc_titles[doc_id]}",
                                  description="Test what you studied over the last few days."))
            tasks.append(dict(task_type="flashcards", document_id=None,
                              title="Review all flashcards that are due",
                              description="Spaced repetition keeps older topics fresh."))
            since_last_review = []
        elif by_day.get(i):
            day_docs = []
            for doc_id, title, topic in by_day[i]:
                tasks.append(dict(task_type="study", document_id=doc_id,
                                  title=f"Study: {topic['title']}",
                                  description=topic.get("description") or f"From {title}."))
                if doc_id not in day_docs:
                    day_docs.append(doc_id)
            for doc_id in day_docs:
                tasks.append(dict(task_type="flashcards", document_id=doc_id,
                                  title=f"Make and review flashcards for {doc_titles[doc_id]}",
                                  description="Generate a few cards on today's topics and go through them."))
                if doc_id not in studied:
                    studied.append(doc_id)
                if doc_id not in since_last_review:
                    since_last_review.append(doc_id)
        else:
            # more days than topics: a lighter practice day
            practice_docs = studied or list(doc_titles)
            doc_id = practice_docs[practice_turn % len(practice_docs)]
            practice_turn += 1
            tasks.append(dict(task_type="flashcards", document_id=None,
                              title="Review all flashcards that are due",
                              description="Short and steady beats cramming."))
            tasks.append(dict(task_type="quiz", document_id=doc_id,
                              title=f"Practice quiz on {doc_titles[doc_id]}",
                              description="Generate a new quiz or retake an old one."))

        _split_minutes(tasks, minutes_per_day)
        for position, task in enumerate(tasks):
            task["date"] = day
            task["position"] = position
        all_tasks.extend(tasks)
    return all_tasks


def fallback_topics(document: Documents, count: int):
    """If the AI fails, split the document by page ranges instead."""
    pages = document.pages or 0
    if pages >= count:
        size = math.ceil(pages / count)
        return [
            {"title": f"{document.title}: pages {start + 1}-{min(start + size, pages)}",
             "description": "Read these pages and note the key ideas."}
            for start in range(0, pages, size)
        ]
    return [{"title": f"{document.title}: part {k + 1} of {count}",
             "description": "Read this part and note the key ideas."} for k in range(count)]


# ------------------------------------------------------------ helpers

def task_to_dict(task: StudyTask, doc_titles=None) -> dict:
    return {
        "id": task.id,
        "plan_id": task.plan_id,
        "document_id": task.document_id,
        "document_title": (doc_titles or {}).get(task.document_id),
        "date": task.date,
        "title": task.title,
        "description": task.description,
        "task_type": task.task_type,
        "minutes": task.minutes,
        "completed": task.completed,
        "completed_at": task.completed_at,
        "position": task.position,
    }


def plan_to_dict(db: Session, plan: StudyPlan, today: date, include_tasks=False) -> dict:
    tasks = (
        db.query(StudyTask)
        .filter(StudyTask.plan_id == plan.id)
        .order_by(StudyTask.date.asc(), StudyTask.position.asc(), StudyTask.id.asc())
        .all()
    )
    doc_ids = {t.document_id for t in tasks if t.document_id} | set(plan.document_ids or [])
    docs = db.query(Documents.id, Documents.title).filter(Documents.id.in_(doc_ids or [-1])).all()
    doc_titles = {d.id: d.title for d in docs}
    done = sum(1 for t in tasks if t.completed)
    result = {
        "id": plan.id,
        "title": plan.title,
        "exam_date": plan.exam_date,
        "start_date": plan.start_date,
        "minutes_per_day": plan.minutes_per_day,
        "documents": [{"id": i, "title": doc_titles.get(i, "Deleted document")} for i in (plan.document_ids or [])],
        "created_at": plan.created_at,
        "total_tasks": len(tasks),
        "completed_tasks": done,
        "progress": round(done / len(tasks) * 100) if tasks else 0,
        "days_left": (plan.exam_date - today).days,
        "overdue_tasks": sum(1 for t in tasks if not t.completed and t.date < today),
        "today_tasks": [task_to_dict(t, doc_titles) for t in tasks if t.date == today],
    }
    if include_tasks:
        result["tasks"] = [task_to_dict(t, doc_titles) for t in tasks]
    return result


def get_user_plan(db: Session, user: User, plan_id: int) -> StudyPlan:
    plan = db.query(StudyPlan).filter(StudyPlan.id == plan_id, StudyPlan.user_id == user.id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Study plan not found")
    return plan


# ------------------------------------------------------------ routes

@router.post("/plans")
def create_plan(
    request: StudyPlanRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    start = request.start_date or date.today()
    if request.exam_date <= start:
        raise HTTPException(status_code=400, detail="The exam date must be after today.")
    if (request.exam_date - start).days > MAX_PLAN_DAYS:
        raise HTTPException(status_code=400, detail=f"Plans can be at most {MAX_PLAN_DAYS} days long.")

    doc_ids = list(dict.fromkeys(request.document_ids))  # remove duplicates, keep order
    documents = db.query(Documents).filter(Documents.id.in_(doc_ids), Documents.user_id == user.id).all()
    if len(documents) != len(doc_ids):
        raise HTTPException(status_code=404, detail="One or more documents were not found")
    documents.sort(key=lambda d: doc_ids.index(d.id))

    total_days = (request.exam_date - start).days
    topics_per_doc = max(2, min(8, round(total_days * 0.7 / len(documents))))

    doc_topics = []
    for document in documents:
        try:
            source = document.summary or document_study_text(document, max_chars=15000)
            topics = ai.extract_topics(source, document.title, max_topics=topics_per_doc)
        except (AIError, HTTPException) as e:
            print(f"Topic extraction failed for {document.id}, using page ranges: {e}")
            topics = fallback_topics(document, topics_per_doc)
        doc_topics.append((document.id, document.title, topics))

    plan = StudyPlan(
        user_id=user.id,
        title=(request.title or "").strip() or f"Exam on {request.exam_date.strftime('%d %b %Y')}",
        exam_date=request.exam_date,
        start_date=start,
        minutes_per_day=request.minutes_per_day,
        document_ids=doc_ids,
    )
    db.add(plan)
    db.flush()

    for task in build_schedule(doc_topics, start, request.exam_date, request.minutes_per_day):
        db.add(StudyTask(plan_id=plan.id, user_id=user.id, **task))
    db.commit()
    db.refresh(plan)
    return plan_to_dict(db, plan, start, include_tasks=True)


@router.get("/plans")
def list_plans(
    today: Optional[date] = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    plans = (
        db.query(StudyPlan)
        .filter(StudyPlan.user_id == user.id)
        .order_by(StudyPlan.exam_date.asc(), StudyPlan.id.desc())
        .all()
    )
    today = today or date.today()
    return [plan_to_dict(db, plan, today) for plan in plans]


@router.get("/plans/{plan_id}")
def get_plan(
    plan_id: int,
    today: Optional[date] = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    plan = get_user_plan(db, user, plan_id)
    return plan_to_dict(db, plan, today or date.today(), include_tasks=True)


@router.delete("/plans/{plan_id}")
def delete_plan(
    plan_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    plan = get_user_plan(db, user, plan_id)
    db.query(StudyTask).filter(StudyTask.plan_id == plan.id).delete(synchronize_session=False)
    db.delete(plan)
    db.commit()
    return {"message": "Study plan deleted"}


@router.post("/plans/{plan_id}/reschedule")
def reschedule_plan(
    plan_id: int,
    request: RescheduleRequest = RescheduleRequest(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Move unfinished tasks from past days onto the days that are left."""
    plan = get_user_plan(db, user, plan_id)
    today = request.today or date.today()
    if plan.exam_date <= today:
        raise HTTPException(status_code=400, detail="The exam date has already passed.")

    missed = (
        db.query(StudyTask)
        .filter(StudyTask.plan_id == plan.id, StudyTask.completed.is_(False), StudyTask.date < today)
        .order_by(StudyTask.date.asc(), StudyTask.position.asc())
        .all()
    )
    remaining_days = [today + timedelta(days=i) for i in range((plan.exam_date - today).days)]
    for index, task in enumerate(missed):
        task.date = remaining_days[index * len(remaining_days) // len(missed)] if missed else today
        task.position = 100 + index  # after that day's own tasks
    db.commit()
    return plan_to_dict(db, plan, today, include_tasks=True)


@router.patch("/study-tasks/{task_id}")
def update_task(
    task_id: int,
    request: TaskUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = db.query(StudyTask).filter(StudyTask.id == task_id, StudyTask.user_id == user.id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    task.completed = request.completed
    task.completed_at = utcnow() if request.completed else None
    db.commit()
    db.refresh(task)
    return task_to_dict(task)
