"""
SEO app config.

Defaults are suitable for offline IIS deployments:
- Elasticsearch 9.x typically runs with HTTPS + security enabled
- For offline/self-signed certs, set ELASTICSEARCH_VERIFY_CERTS=False
"""

import os
from django.conf import settings


def _get(name: str, default):
    return getattr(settings, name, os.getenv(name, default))


def _as_bool(val, default=False) -> bool:
    if val is None:
        return default
    return str(val).strip().lower() in ("1", "true", "yes", "y", "on")


# -----------------------------
# Elasticsearch connection
# -----------------------------
ELASTICSEARCH_URL = _get("ELASTICSEARCH_URL", "https://localhost:9200")
ELASTICSEARCH_INDEX = _get("ELASTICSEARCH_INDEX", "seo_pages")
CLICK_EVENTS_INDEX = _get("CLICK_EVENTS_INDEX", "seo_page_clicks")

ELASTICSEARCH_USER = _get("ELASTICSEARCH_USER", "elastic")
ELASTICSEARCH_PASSWORD = _get("ELASTICSEARCH_PASSWORD", "")
ELASTICSEARCH_VERIFY_CERTS = _as_bool(_get("ELASTICSEARCH_VERIFY_CERTS", "False"), default=False)

# Client timeout (seconds)
REQUEST_TIMEOUT = float(_get("SEO_REQUEST_TIMEOUT", 30))

# Crawler user agent
USER_AGENT = _get("SEO_USER_AGENT", "OfflineSEOEngine/1.0")

# -----------------------------
# Crawl behavior
# -----------------------------
CRAWL_CONCURRENCY = int(_get("SEO_CRAWL_CONCURRENCY", 5))
CRAWL_MAX_RETRIES = int(_get("SEO_CRAWL_MAX_RETRIES", 3))
CRAWL_RETRY_BACKOFF = float(_get("SEO_CRAWL_RETRY_BACKOFF", 1.5))

# If you crawl internal HTTPS sites with self-signed certs, set SEO_VERIFY_SSL=False
SEO_VERIFY_SSL = _as_bool(_get("SEO_VERIFY_SSL", "True"), default=True)

# -----------------------------
# Ranking config
# -----------------------------
RANKING_DECAY_PER_HOUR = float(_get("SEO_RANKING_DECAY_PER_HOUR", 0.05))
RECENT_CLICK_DECAY_MULTIPLIER = float(_get("SEO_RECENT_CLICK_DECAY_MULTIPLIER", 0.85))

# How often you'd run the decay job (if you schedule it).
DECAY_JOB_INTERVAL_SECONDS = int(_get("SEO_DECAY_JOB_INTERVAL_SECONDS", 1800))
