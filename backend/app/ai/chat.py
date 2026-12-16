"""
All prompts sent to Gemini.

Every function either returns clean Python data or raises AIError,
which the routers turn into a friendly 502 error instead of a crash.
"""
import json
import re
from functools import lru_cache

from app.ai import store
from app.ai.errors import explain_ai_error, log_ai_error
from app.config import AI_MAX_RETRIES, AI_TIMEOUT_SECONDS, GEMINI_MODEL, GOOGLE_API_KEY


class AIError(Exception):
    pass


@lru_cache(maxsize=1)
def get_llm():
    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(
        model=GEMINI_MODEL,
        google_api_key=GOOGLE_API_KEY,
        vertexai=False,  # always the normal Gemini API (where AI Studio keys work)
        max_retries=AI_MAX_RETRIES,  # few retries, so a used-up limit fails fast instead of hanging
        timeout=AI_TIMEOUT_SECONDS,
    )


def call_llm(prompt: str) -> str:
    try:
        response = get_llm().invoke(prompt)
    except Exception as e:  # network error, quota, bad key...
        log_ai_error("chat model", e)
        raise AIError(explain_ai_error(e)) from e
    text = response.text if isinstance(response.text, str) else str(response.content)
    if not text.strip():
        raise AIError("The AI returned an empty answer. Please try again.")
    return text


def parse_json(text: str):
    """
    Models sometimes wrap JSON in ```json fences or add a sentence before it.
    This pulls out the first JSON array/object it can find.
    """
    cleaned = re.sub(r"```(?:json)?", "", text).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass
    for open_char, close_char in (("[", "]"), ("{", "}")):
        start, end = cleaned.find(open_char), cleaned.rfind(close_char)
        if start != -1 and end > start:
            try:
                return json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError:
                continue
    raise AIError("The AI returned an unreadable answer. Please try again.")


def _bullet_list(items):
    return "\n".join(f"- {item}" for item in items) or "(none yet)"


# ---------------------------------------------------------------- chat

def ask_question(question, document_id, history):
    """Answer a question using only the document. Returns (answer, sources)."""
    try:
        docs = store.search(question, document_id)
    except Exception as e:
        log_ai_error("document search (embeddings)", e)
        raise AIError(explain_ai_error(e)) from e

    context_parts = []
    sources = []
    seen = set()
    for i, doc in enumerate(docs, start=1):
        page = doc.metadata.get("page")
        page_number = page + 1 if isinstance(page, int) else None
        label = f"[Source {i}{f', page {page_number}' if page_number else ''}]"
        context_parts.append(f"{label}\n{doc.page_content}")

        # one source per page (or per distinct excerpt when there are no pages)
        snippet = " ".join(doc.page_content.split())
        snippet = snippet[:160] + ("…" if len(snippet) > 160 else "")
        key = page_number if page_number is not None else snippet
        if key not in seen and len(sources) < 3:
            seen.add(key)
            sources.append({"page": page_number, "snippet": snippet})

    conversation = "\n".join(f"{msg.role.capitalize()}: {msg.content}" for msg in history)

    prompt = f"""
You are Grace, an AI Study Buddy. Your job is to help students understand their study material.

Rules:
- Use ONLY the information in the context below when answering factual questions.
- If the user asks for an explanation, teach the concept in simple English with an example.
- If the user asks for a summary, summarize.
- If the user asks for a quiz, write a few quiz questions.
- If the answer is not in the context, say you couldn't find it in this document.
- When you use a fact from a page, mention it like "(page 4)".
- Format with Markdown: headings, bullet points, **bold** key terms. Never write one huge paragraph.
- Keep answers concise unless the user asks for detail.
- Use the conversation history to understand follow-ups like "it", "that" or "this".

Context:
{chr(10).join(context_parts) or "(no matching text found)"}

Conversation history:
{conversation or "(new conversation)"}

Question:
{question}
"""
    return call_llm(prompt), sources


# ---------------------------------------------------------------- flashcards

def generate_flashcards(text, existing_questions, count=5):
    prompt = f"""
You are Grace, an AI Study Buddy.

Already generated questions (do NOT repeat or paraphrase these):
{_bullet_list(existing_questions)}

Generate EXACTLY {count} flashcards from the study material below.

Rules:
- Return ONLY a JSON array, nothing else.
- Every flashcard is an object with "question" and "answer" (both strings).
- Questions test important concepts. Answers are short (one or two sentences).
- Cover different concepts from the material.
- If there are no new concepts left, return [].

Example:
[{{"question": "What is TCP?", "answer": "Transmission Control Protocol, a reliable connection-based transport protocol."}}]

Study material:
{text}
"""
    data = parse_json(call_llm(prompt))
    if not isinstance(data, list):
        raise AIError("The AI returned flashcards in the wrong format. Please try again.")

    existing = {q.strip().lower() for q in existing_questions}
    cards = []
    for item in data:
        if not isinstance(item, dict):
            continue
        question = str(item.get("question", "")).strip()
        answer = str(item.get("answer", "")).strip()
        if question and answer and question.lower() not in existing:
            cards.append({"question": question, "answer": answer})
            existing.add(question.lower())
    return cards


# ---------------------------------------------------------------- quizzes

def generate_quiz(text, existing_questions=None, count=5):
    existing_questions = existing_questions or []
    prompt = f"""
You are Grace, an AI Study Buddy.

Already generated questions (do NOT repeat these):
{_bullet_list(existing_questions)}

Generate EXACTLY {count} multiple choice questions from the study material below.

Rules:
- Return ONLY a JSON array, nothing else.
- Each item has:
  - "question": string
  - "options": array of exactly 4 distinct, plausible strings
  - "correct_answer": integer 0-3 (index of the correct option)
  - "explanation": string explaining why the answer is correct

Example:
[{{"question": "Which OSI layer handles routing?", "options": ["Data Link", "Network", "Transport", "Session"], "correct_answer": 1, "explanation": "The Network layer (Layer 3) forwards and routes packets."}}]

Study material:
{text}
"""
    data = parse_json(call_llm(prompt))
    if not isinstance(data, list):
        raise AIError("The AI returned the quiz in the wrong format. Please try again.")

    questions = []
    for item in data:
        if not isinstance(item, dict):
            continue
        options = item.get("options")
        correct = item.get("correct_answer")
        if isinstance(correct, str) and correct.isdigit():
            correct = int(correct)
        if (
            isinstance(item.get("question"), str)
            and isinstance(options, list)
            and len(options) == 4
            and isinstance(correct, int)
            and 0 <= correct <= 3
        ):
            questions.append({
                "question": item["question"].strip(),
                "options": [str(o).strip() for o in options],
                "correct_answer": correct,
                "explanation": str(item.get("explanation", "")).strip(),
            })
    if not questions:
        raise AIError("The AI couldn't build a valid quiz. Please try again.")
    return questions


# ---------------------------------------------------------------- summary

def generate_summary(text, title):
    prompt = f"""
You are Grace, an AI Study Buddy. Write a study summary of the document "{title}".

Format (Markdown):
## Overview
Two or three sentences on what the document covers.

## Key concepts
5-8 bullet points. **Bold** the term, then explain it simply.

## Remember for the exam
3-5 short bullet points of the most testable facts.

Use only the material below. Be concise.

Material:
{text}
"""
    return call_llm(prompt).strip()


# ---------------------------------------------------------------- study plan

def extract_topics(text, title, max_topics=8):
    """Split a document into study topics, in the order they appear."""
    prompt = f"""
You are Grace, an AI Study Buddy. Break the document "{title}" into at most {max_topics}
study topics, in the order they appear in the material.

Return ONLY a JSON array. Each item: {{"title": "short topic name", "description": "one sentence on what to learn"}}

Material:
{text}
"""
    data = parse_json(call_llm(prompt))
    if not isinstance(data, list):
        raise AIError("The AI returned topics in the wrong format.")
    topics = []
    for item in data[:max_topics]:
        if isinstance(item, dict) and str(item.get("title", "")).strip():
            topics.append({
                "title": str(item["title"]).strip()[:120],
                "description": str(item.get("description", "")).strip(),
            })
    if not topics:
        raise AIError("The AI couldn't find topics in this document.")
    return topics
