"""
Turns errors from Google Gemini into short, clear messages.

Before this file existed, every AI problem showed the same message
("The AI service is not responding"), so it was impossible to tell a bad
API key from a used-up free limit. Now the user sees the real reason, and
the full technical error is still printed in the backend terminal.
"""
from app.config import GEMINI_MODEL, GOOGLE_API_KEY


def _full_text(error: BaseException) -> str:
    """The error message plus the messages of the errors that caused it."""
    parts = []
    seen = set()
    while error is not None and id(error) not in seen:
        seen.add(id(error))
        parts.append(f"{type(error).__name__}: {error}")
        error = error.__cause__ or error.__context__
    return " | ".join(parts)


def explain_ai_error(error: BaseException) -> str:
    text = _full_text(error)
    low = text.lower()

    if not GOOGLE_API_KEY:
        return "GOOGLE_API_KEY is missing in backend/.env. Add your Gemini API key and restart the backend."

    if any(s in low for s in ("api_key_invalid", "api key not valid", "api key expired", "unauthenticated",
                              "access_token_type_unsupported", "permission_denied", "401", "403")):
        hint = ""
        if GOOGLE_API_KEY.startswith("AIza"):
            hint = " Google no longer accepts old keys that start with 'AIza'."
        return ("Google rejected the Gemini API key." + hint +
                " Create a new key at aistudio.google.com/apikey, paste it as GOOGLE_API_KEY in "
                "backend/.env, and restart the backend.")

    if any(s in low for s in ("resource_exhausted", "429", "quota", "rate limit")):
        return ("The free Gemini limit is used up for now. Wait about a minute and try again. "
                "If it keeps happening today, the daily free limit is reached — try again tomorrow.")

    if "not_found" in low or ("404" in low and "model" in low) or "is not found" in low:
        other = "gemini-2.5-flash" if GEMINI_MODEL == "gemini-3.1-flash-lite" else "gemini-3.1-flash-lite"
        return (f"The Gemini model '{GEMINI_MODEL}' was not found. In backend/.env set GEMINI_MODEL={other} "
                "(or another current model), then restart the backend.")

    if "location is not supported" in low or "failed_precondition" in low:
        return "Gemini is not available for this account or region right now (FAILED_PRECONDITION)."

    if any(s in low for s in ("connecterror", "connection", "getaddrinfo", "name or service not known",
                              "timed out", "timeout", "ssl", "proxy", "network")):
        return "The backend can't reach Google Gemini. Check your internet connection and try again."

    if any(s in low for s in ("503", "unavailable", "overloaded", "500 internal", "internal error")):
        return "Gemini is busy right now. Please try again in a few seconds."

    if "safety" in low or "blocked" in low:
        return "Gemini refused to answer this request. Try asking in a different way."

    return "Something went wrong with the AI. Check the backend terminal for the exact error."


def log_ai_error(where: str, error: BaseException):
    print(f"\n[Gemini error in {where}] {_full_text(error)}\n")
