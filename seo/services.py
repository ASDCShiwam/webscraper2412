import threading
from typing import Callable, Optional
import logging

logger = logging.getLogger(__name__)

from .web_crawler import crawl_website
from .index_schemas import ensure_indices
from .es_client import get_es
from .config import _get  # reuse your config getter


def run_crawl_in_background(
    start_url: str,
    *,
    max_pages: int,
    same_domain_only: bool,  # kept for UI compatibility
    status_cb: Optional[Callable[[str, dict], None]] = None,
) -> threading.Thread:
    """
    Start website crawl + ES indexing in a daemon thread.

    Works for:
    - Local runserver
    - IIS (wfastcgi) workers

    Elasticsearch:
    - HTTPS + basic auth + optional cert verification handled in get_es()
    """

    # For offline / internal networks with self-signed certs
    # Set SEO_VERIFY_SSL=False in .env to crawl such sites.
    verify_ssl = str(_get("SEO_VERIFY_SSL", "True")).lower() in ("1", "true", "yes")

    def _emit(msg: str, payload: dict):
        if status_cb:
            status_cb(msg, payload)

    def progress_callback(payload: dict):
        msg = payload.get("message", "")
        _emit(msg, payload)

    def _runner():
        try:
            es = get_es()
            ensure_indices(es)

            _emit(
                "Website crawl started",
                {
                    "state": "Running",
                    "website": start_url,
                    "pages_indexed": 0,
                    "pages_failed": 0,
                    "pages_visited": 0,
                },
            )

            # IMPORTANT: web crawler indexes into ES (HTML -> parse -> index)
            result = crawl_website(
                start_url=start_url,
                max_pages=max_pages,
                max_depth=5,
                verify_ssl=verify_ssl,
                progress_cb=progress_callback,
            )

            _emit(
                "Website crawl completed",
                {
                    "state": "Completed",
                    "website": start_url,
                    "pages_indexed": int(result.get("pages_indexed", 0) or 0),
                    "pages_failed": int(result.get("pages_failed", 0) or 0),
                    "pages_visited": int(result.get("pages_visited", 0) or 0),
                },
            )

        except Exception as exc:
            logger.exception("SEO crawl thread failed: %s", exc)
            _emit(
                "Crawl failed",
                {
                    "state": "Error",
                    "website": start_url,
                    "message": f"{type(exc).__name__}: {exc}",
                },
            )

    t = threading.Thread(target=_runner, daemon=True)
    t.start()
    return t
