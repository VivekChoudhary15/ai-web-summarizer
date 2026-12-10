import { useState } from 'react'
import './App.css'

// Empty in dev (Vite proxies /api) and on Vercel (same origin).
// Set VITE_API_URL only if the backend is hosted on a different domain.
const API_BASE = import.meta.env.VITE_API_URL || ''

const EXAMPLES = [
  'https://en.wikipedia.org/wiki/Web_scraping',
  'https://react.dev/learn',
  'https://www.python.org/about/',
]

function hostname(url) {
  try {
    return new URL(url).hostname.replace(/^www\./, '')
  } catch {
    return url
  }
}

export default function App() {
  const [url, setUrl] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)
  const [copied, setCopied] = useState(false)

  async function handleSubmit(e) {
    e.preventDefault()
    const target = url.trim()
    if (!target || loading) return

    setLoading(true)
    setError('')
    setResult(null)
    setCopied(false)

    try {
      const res = await fetch(`${API_BASE}/api/summarize`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url: target }),
      })
      const data = await res.json().catch(() => null)
      if (!res.ok) {
        const detail = data?.detail
        throw new Error(
          typeof detail === 'string' ? detail : `Request failed (HTTP ${res.status}).`,
        )
      }
      setResult(data)
    } catch (err) {
      setError(
        err instanceof TypeError
          ? 'Could not reach the server. Is the backend running?'
          : err.message,
      )
    } finally {
      setLoading(false)
    }
  }

  async function copySummary() {
    if (!result) return
    const text = [
      result.title,
      result.url,
      '',
      result.tldr,
      ...result.key_points.map((p) => `• ${p}`),
    ].join('\n')
    try {
      await navigator.clipboard.writeText(text)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch {
      /* clipboard not available */
    }
  }

  return (
    <main className="page">
      <header className="hero">
        <span className="badge">AI · Web Scraper</span>
        <h1>Summarize any web page</h1>
        <p className="subtitle">
          Paste a link, and we&apos;ll read the page and give you the key points in seconds.
        </p>
      </header>

      <form className="search" onSubmit={handleSubmit}>
        <label htmlFor="url" className="sr-only">Web page URL</label>
        <input
          id="url"
          type="text"
          inputMode="url"
          autoComplete="url"
          placeholder="https://example.com/article"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          disabled={loading}
          autoFocus
        />
        <button type="submit" disabled={loading || !url.trim()}>
          {loading ? 'Summarizing…' : 'Summarize'}
        </button>
      </form>

      {!loading && !result && !error && (
        <div className="examples">
          <span>Try:</span>
          {EXAMPLES.map((ex) => (
            <button key={ex} type="button" className="chip" onClick={() => setUrl(ex)}>
              {hostname(ex)}
            </button>
          ))}
        </div>
      )}

      <section aria-live="polite">
        {loading && (
          <div className="card loading">
            <div className="spinner" aria-hidden="true" />
            <div>
              <p className="loading-title">Loading...</p>
              <p className="muted">Scraping the page and asking the AI for a summary.</p>
            </div>
          </div>
        )}

        {error && (
          <div className="card error" role="alert">
            <strong>Something went wrong</strong>
            <p>{error}</p>
          </div>
        )}

        {result && (
          <article className="card result">
            <div className="result-head">
              <div>
                <h2>{result.title || hostname(result.url)}</h2>
                <a href={result.url} target="_blank" rel="noreferrer" className="source">
                  {hostname(result.url)} ↗
                </a>
              </div>
              <button type="button" className="ghost" onClick={copySummary}>
                {copied ? 'Copied!' : 'Copy'}
              </button>
            </div>

            <h3>TL;DR</h3>
            <p className="tldr">{result.tldr}</p>

            {result.key_points.length > 0 && (
              <>
                <h3>Key points</h3>
                <ul className="points">
                  {result.key_points.map((point, i) => (
                    <li key={i}>{point}</li>
                  ))}
                </ul>
              </>
            )}

            <footer className="meta">
              <span>{result.word_count.toLocaleString()} words scraped</span>
              {result.truncated && <span>long page, first part summarized</span>}
              <span>{result.model}</span>
            </footer>
          </article>
        )}
      </section>
    </main>
  )
}
