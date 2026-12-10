"""Summarize text with a free AI API (Groq or Google Gemini)."""

import json
import os

import requests

SYSTEM_PROMPT = (
    "You summarize web pages. Reply ONLY with a JSON object of the form "
    '{"tldr": "<2-3 sentence summary>", "key_points": ["<point>", ...]} '
    "with 3 to 5 concise key points. Be factual and only use the page content."
)


class SummarizeError(Exception):
    """Raised when the AI provider is not configured or fails."""


def _user_prompt(title: str, text: str) -> str:
    return f"Page title: {title or 'Unknown'}\n\nPage content:\n{text}"


def _summarize_groq(api_key: str, title: str, text: str) -> tuple[str, str]:
    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": _user_prompt(title, text)},
        ],
        "temperature": 0.3,
        "max_tokens": 2000,
        "response_format": {"type": "json_object"},
    }
    if "gpt-oss" in model:
        payload["reasoning_effort"] = "low"  # reasoning model: keep it fast
    resp = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json=payload,
        timeout=45,
    )
    if resp.status_code != 200:
        raise SummarizeError(f"Groq API error ({resp.status_code}): {_error_message(resp)}")
    return resp.json()["choices"][0]["message"]["content"], f"Groq · {model}"


def _summarize_gemini(api_key: str, title: str, text: str) -> tuple[str, str]:
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    resp = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        headers={"x-goog-api-key": api_key},
        json={
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": _user_prompt(title, text)}]}],
            "generationConfig": {
                "temperature": 0.3,
                "responseMimeType": "application/json",
            },
        },
        timeout=45,
    )
    if resp.status_code != 200:
        raise SummarizeError(f"Gemini API error ({resp.status_code}): {_error_message(resp)}")
    try:
        parts = resp.json()["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError):
        raise SummarizeError("Gemini returned an empty response.")
    return "".join(p.get("text", "") for p in parts), f"Gemini · {model}"


def _error_message(resp: requests.Response) -> str:
    try:
        return resp.json()["error"]["message"]
    except Exception:
        return resp.text[:200]


def _parse(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.strip("`").removeprefix("json").strip()
    try:
        data = json.loads(raw)
        tldr = str(data.get("tldr", "")).strip()
        points = [str(p).strip() for p in data.get("key_points", []) if str(p).strip()]
        if tldr or points:
            return {"tldr": tldr, "key_points": points}
    except (json.JSONDecodeError, AttributeError):
        pass
    return {"tldr": raw, "key_points": []}  # model ignored the format; show plain text


def summarize(title: str, text: str) -> dict:
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    try:
        if groq_key:
            raw, model = _summarize_groq(groq_key, title, text)
        elif gemini_key:
            raw, model = _summarize_gemini(gemini_key, title, text)
        else:
            raise SummarizeError(
                "No AI API key configured. Set GROQ_API_KEY or GEMINI_API_KEY in backend/.env."
            )
    except requests.exceptions.Timeout:
        raise SummarizeError("The AI service took too long to respond. Please try again.")
    except requests.exceptions.RequestException as exc:
        raise SummarizeError(f"Could not reach the AI service: {exc.__class__.__name__}.")
    return {**_parse(raw), "model": model}
