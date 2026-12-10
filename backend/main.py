"""FastAPI app: POST /api/summarize { "url": "..." } -> AI summary of the page."""

from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Load backend/.env for local development (on Vercel, env vars come from the dashboard).
load_dotenv(Path(__file__).resolve().parent / ".env")

from .scraper import ScrapeError, scrape  # noqa: E402
from .summarizer import SummarizeError, summarize  # noqa: E402

app = FastAPI(title="AI Web Summarizer")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class SummarizeRequest(BaseModel):
    url: str


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/summarize")
def summarize_url(req: SummarizeRequest):
    try:
        page = scrape(req.url)
    except ScrapeError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    try:
        result = summarize(page["title"], page["text"])
    except SummarizeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    return {
        "url": page["url"],
        "title": page["title"],
        "word_count": page["word_count"],
        "truncated": page["truncated"],
        **result,
    }
