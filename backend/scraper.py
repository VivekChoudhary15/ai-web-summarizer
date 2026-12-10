"""Fetch a web page and extract its main readable text."""

import ipaddress
import re
import socket
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

MAX_DOWNLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_TEXT_CHARS = 15_000  # keep the AI prompt within free-tier limits
REQUEST_TIMEOUT = 15

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

# Tags that almost never contain the main content of a page.
NOISE_TAGS = [
    "script", "style", "noscript", "template", "svg", "canvas", "iframe",
    "nav", "header", "footer", "aside", "form", "button", "input", "select",
]


class ScrapeError(Exception):
    """Raised when a page cannot be fetched or contains no usable text."""


def normalize_url(raw: str) -> str:
    url = (raw or "").strip()
    if not url:
        raise ScrapeError("Please provide a URL.")
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", url):
        url = "https://" + url
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ScrapeError("Only valid http(s) URLs are supported.")
    return url


def _assert_public_host(hostname: str) -> None:
    """Block requests to localhost / private networks (basic SSRF protection)."""
    try:
        infos = socket.getaddrinfo(hostname, None)
    except socket.gaierror:
        raise ScrapeError(f"Could not resolve host '{hostname}'.")
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global:
            raise ScrapeError("URLs pointing to private or local networks are not allowed.")


def fetch_html(url: str) -> tuple[str, str]:
    """Download a page, following redirects safely. Returns (final_url, html)."""
    session = requests.Session()
    current = url
    for _ in range(5):  # follow at most 5 redirects, checking each hop
        _assert_public_host(urlparse(current).hostname)
        try:
            resp = session.get(
                current, headers=HEADERS, timeout=REQUEST_TIMEOUT,
                allow_redirects=False, stream=True,
            )
        except requests.exceptions.Timeout:
            raise ScrapeError("The website took too long to respond.")
        except requests.exceptions.RequestException as exc:
            raise ScrapeError(f"Could not reach the website: {exc.__class__.__name__}.")

        if resp.is_redirect or resp.is_permanent_redirect:
            location = resp.headers.get("Location")
            resp.close()
            if not location:
                break
            current = requests.compat.urljoin(current, location)
            if urlparse(current).scheme not in ("http", "https"):
                raise ScrapeError("Redirected to an unsupported URL scheme.")
            continue

        if resp.status_code >= 400:
            resp.close()
            raise ScrapeError(f"The website responded with HTTP {resp.status_code}.")

        content_type = resp.headers.get("Content-Type", "")
        if content_type and "html" not in content_type and "text" not in content_type:
            resp.close()
            raise ScrapeError(f"URL is not an HTML page (content type: {content_type.split(';')[0]}).")

        body = b""
        for chunk in resp.iter_content(64 * 1024):
            body += chunk
            if len(body) > MAX_DOWNLOAD_BYTES:
                break
        resp.close()
        encoding = resp.encoding if resp.encoding and resp.encoding.lower() != "iso-8859-1" else None
        encoding = encoding or resp.apparent_encoding or "utf-8"
        return current, body.decode(encoding, errors="replace")

    raise ScrapeError("Too many redirects.")


def extract_text(html: str) -> tuple[str, str]:
    """Return (title, main_text) from an HTML document."""
    soup = BeautifulSoup(html, "html.parser")

    title = ""
    og_title = soup.find("meta", property="og:title")
    if og_title and og_title.get("content"):
        title = og_title["content"].strip()
    elif soup.title and soup.title.string:
        title = soup.title.string.strip()

    for tag in soup(NOISE_TAGS):
        tag.decompose()

    # Prefer the semantic main-content container when the page has one.
    root = soup.find("article") or soup.find("main") or soup.find(attrs={"role": "main"}) or soup.body or soup

    blocks = []
    for el in root.find_all(["h1", "h2", "h3", "h4", "p", "li", "blockquote", "pre", "td"]):
        text = " ".join(el.get_text(" ", strip=True).split())
        if len(text) >= 25 or (el.name.startswith("h") and text):
            blocks.append(text)

    text = "\n".join(dict.fromkeys(blocks))  # drop exact duplicates, keep order
    if len(text) < 200:  # fall back to all visible text for unusual layouts
        text = " ".join(root.get_text(" ", strip=True).split())

    return title, text


def scrape(raw_url: str) -> dict:
    url = normalize_url(raw_url)
    final_url, html = fetch_html(url)
    title, text = extract_text(html)
    if len(text.split()) < 20:
        raise ScrapeError(
            "Couldn't find enough readable text on that page. "
            "It may rely on JavaScript to render its content."
        )
    word_count = len(text.split())
    return {
        "url": final_url,
        "title": title,
        "text": text[:MAX_TEXT_CHARS],
        "word_count": word_count,
        "truncated": len(text) > MAX_TEXT_CHARS,
    }
