# AI Web Page Summarizer

A full-stack app that takes a web page URL, scrapes its main text and uses a **free AI API** (Groq or Google Gemini) to produce a short summary: a TL;DR plus key points.

**Live demo:** https://ai-web-summarizer-rho.vercel.app

![Stack](https://img.shields.io/badge/frontend-React%20%2B%20Vite-61dafb) ![Stack](https://img.shields.io/badge/backend-Python%20FastAPI-009688) ![AI](https://img.shields.io/badge/AI-Groq%20%7C%20Gemini-4f46e5)

## How it works

```
 React UI ──POST /api/summarize {url}──▶ FastAPI backend
                                            │ 1. fetch page (requests)
                                            │ 2. extract main text (BeautifulSoup)
                                            │ 3. summarize (Groq / Gemini API)
 React UI ◀──── {title, tldr, key_points} ──┘
```

- **Frontend** (`frontend/`): React + Vite. URL input, **Summarize** button, a "Loading..." state while the backend works, and a result card with title, source link, TL;DR, key points and a copy button.
- **Backend** (`backend/`): Python + FastAPI. One endpoint, `POST /api/summarize`. It:
  - downloads the page (http/https only; requests to localhost and private networks are blocked),
  - removes scripts, navigation, headers, footers and similar markup, prefers `<article>` / `<main>` content, and keeps up to about 15k characters,
  - sends the text to Groq (`openai/gpt-oss-120b`) or Gemini (`gemini-2.5-flash`) and returns structured JSON.
- **Deployment** (`api/index.py` + `vercel.json`): on Vercel, the React build is served as static files and the same FastAPI app runs as a Python serverless function.

## Project structure

```
.
├── api/
│   └── index.py          # Vercel entry point (imports backend.main:app)
├── backend/
│   ├── main.py           # FastAPI app + /api/summarize endpoint
│   ├── scraper.py        # fetch + extract page text
│   ├── summarizer.py     # Groq / Gemini API calls
│   ├── requirements.txt
│   └── .env.example      # copy to backend/.env and add your key
├── frontend/
│   ├── src/App.jsx       # UI
│   ├── src/App.css
│   └── vite.config.js    # proxies /api → http://127.0.0.1:8000 in dev
├── requirements.txt      # Python deps for Vercel
└── vercel.json
```

## Running locally

### Prerequisites

- **Python 3.10+**
- **Node.js 18+** and npm
- A **free AI API key**. Use either:
  - **Groq** (recommended): https://console.groq.com/keys
  - **Google Gemini**: https://aistudio.google.com/app/apikey

### 1. Clone

```bash
git clone https://github.com/VivekChoudhary15/ai-web-summarizer.git
cd ai-web-summarizer
```

### 2. Add your API key (the `.env` file)

The `.env` file goes in the **`backend/` folder**, at `backend/.env`. Create it from the example:

```bash
# macOS / Linux / Git Bash
cp backend/.env.example backend/.env

# Windows PowerShell
Copy-Item backend\.env.example backend\.env
```

Then open `backend/.env` and fill in **one** of the keys:

```env
GROQ_API_KEY=gsk_your_key_here
# or
GEMINI_API_KEY=your_gemini_key_here
```

If both keys are set, Groq is used. `.env` is git-ignored, so your key is never committed.

### 3. Start the backend (port 8000)

Run these from the **repository root**, not from inside `backend/`:

```bash
python -m venv .venv

# activate the virtual environment
source .venv/bin/activate          # macOS / Linux
source .venv/Scripts/activate      # Windows Git Bash
.venv\Scripts\Activate.ps1         # Windows PowerShell

pip install -r backend/requirements.txt
uvicorn backend.main:app --reload --port 8000
```

Check that it's running: http://127.0.0.1:8000/api/health should return `{"status":"ok"}`. Interactive API docs are at http://127.0.0.1:8000/docs.

### 4. Start the frontend (port 5173)

In a **second terminal**:

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**, paste a URL and click **Summarize**.
The Vite dev server forwards `/api/*` requests to the backend on port 8000, so no extra configuration is needed.

## API

`POST /api/summarize`

```json
{ "url": "https://en.wikipedia.org/wiki/Web_scraping" }
```

Response:

```json
{
  "url": "https://en.wikipedia.org/wiki/Web_scraping",
  "title": "Web scraping - Wikipedia",
  "word_count": 4704,
  "truncated": true,
  "tldr": "Web scraping is the automated extraction of data from websites ...",
  "key_points": ["...", "..."],
  "model": "Groq · openai/gpt-oss-120b"
}
```

Errors return `{"detail": "<message>"}`: **422** if the page can't be scraped (bad URL, unreachable, no readable text) and **502** if the AI provider fails.

## Deploying to Vercel

The repo is ready to deploy on Vercel with no changes:

1. Import the GitHub repo at https://vercel.com/new (or run `vercel` from the repo root).
2. Under **Settings → Environment Variables**, add `GROQ_API_KEY` (or `GEMINI_API_KEY`).
3. Deploy. `vercel.json` builds `frontend/` and turns `api/index.py` into a Python function that handles `/api/*`.

## Limitations

- Only static HTML is scraped. Pages that render their content with JavaScript, or that sit behind logins or bot protection, may return little or no text.
- Very long pages are cut to the first ~15,000 characters before summarizing, to stay within free-tier limits.
