import logging
from collections import deque
from urllib.parse import urljoin, urldefrag, urlparse

import requests
from bs4 import BeautifulSoup

from .parser_cleaner import parse_html
from .indexer import Indexer

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Connection": "keep-alive",
}

SKIP_EXT = {
    ".jpg", ".jpeg", ".png", ".gif", ".css", ".js", ".ico", ".svg", ".woff", ".ttf",
    ".mp4", ".mp3", ".zip", ".rar", ".7z", ".exe", ".msi",
    ".pdf",
}


def _same_host(seed: str, url: str) -> bool:
    a = urlparse(seed)
    b = urlparse(url)
    return (a.scheme, a.netloc) == (b.scheme, b.netloc)


def _is_http(url: str) -> bool:
    p = urlparse(url)
    return p.scheme in {"http", "https"}


def crawl_website(
    start_url: str,
    max_pages: int = 100,
    max_depth: int = 2,
    verify_ssl: bool = True,   # ✅ ALWAYS TRUE by default
    progress_cb=None,
):
    """
    Crawl HTML pages, parse meta/title/headings/content, store into Elasticsearch.
    """
    def emit(msg: str, **extra):
        if progress_cb:
            progress_cb({"message": msg, **extra})

    start_url = (start_url or "").strip()
    if not start_url:
        emit("Start URL is empty")
        return {"pages_indexed": 0, "pages_visited": 0}

    session = requests.Session()
    session.headers.update(HEADERS)

    indexer = Indexer()

    q = deque([(start_url, 0)])
    visited = set()
    pages_indexed = 0

    emit("Website crawl started", start_url=start_url)

    while q:
        url, depth = q.popleft()
        if url in visited:
            continue
        visited.add(url)

        if depth > max_depth:
            continue
        if len(visited) > max_pages:
            emit(f"Reached max_pages={max_pages}")
            break

        if not _is_http(url) or not _same_host(start_url, url):
            continue

        try:
            emit(f"Fetching: {url}", url=url, depth=depth)
            resp = session.get(url, timeout=20, verify=verify_ssl, allow_redirects=True)
        except Exception as ex:
            emit(f"Fetch failed: {url} ({ex})")
            continue

        if resp.status_code != 200:
            emit(f"Skipped {url}: HTTP {resp.status_code}")
            continue

        content_type = (resp.headers.get("Content-Type") or "").lower()
        if "text/html" not in content_type and "application/xhtml+xml" not in content_type:
            emit(f"Skipped (not html): {url}")
            continue

        html = resp.text or ""
        if not html.strip():
            emit(f"Skipped (empty html): {url}")
            continue

        final_url = str(resp.url)

        # Parse and index
        doc = parse_html(final_url, html)
        indexer.index_document(doc)
        pages_indexed += 1
        emit(f"Indexed: {final_url}", indexed=pages_indexed)

        # Extract links for next depth
        try:
            soup = BeautifulSoup(html, "lxml")
        except Exception:
            continue

        for a in soup.select("a[href]"):
            href = (a.get("href") or "").strip()
            if not href:
                continue

            href, _ = urldefrag(href)
            if not href or href == "#":
                continue

            full = urljoin(final_url, href)
            if not _is_http(full) or not _same_host(start_url, full):
                continue

            p = urlparse(full)
            path = (p.path or "").lower()

            if any(path.endswith(ext) for ext in SKIP_EXT):
                continue

            if full not in visited:
                q.append((full, depth + 1))

    emit("Website crawl finished", pages_indexed=pages_indexed, pages_visited=len(visited))
    return {"pages_indexed": pages_indexed, "pages_visited": len(visited)}
