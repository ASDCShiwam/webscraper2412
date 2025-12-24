import json
from datetime import datetime, timezone as dt_timezone
from typing import Optional

from django.core.cache import cache
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, JsonResponse, HttpResponseBadRequest
from django.shortcuts import render, redirect
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from .es_client import get_es
from .forms import WebsiteCrawlForm, SearchForm
from .index_schemas import ensure_indices
from .models import WebsiteCrawlRun
from .ranking import compute_ranking_score, current_time_ms
from .config import (
    ELASTICSEARCH_INDEX,
    CLICK_EVENTS_INDEX,
    RANKING_DECAY_PER_HOUR,
    RECENT_CLICK_DECAY_MULTIPLIER,
)
from .services import run_crawl_in_background

CLICK_UPDATE_SCRIPT = """if (ctx._source == null) { ctx._source = new HashMap(); }
if (!ctx._source.containsKey('clicks_total') || ctx._source.clicks_total == null) { ctx._source.clicks_total = 0; }
if (!ctx._source.containsKey('recent_clicks') || ctx._source.recent_clicks == null) { ctx._source.recent_clicks = 0.0; }

long prevLast = (ctx._source.containsKey('last_clicked_at_ms') && ctx._source.last_clicked_at_ms != null)
    ? ctx._source.last_clicked_at_ms
    : params.now_ms;

ctx._source.clicks_total = ctx._source.clicks_total + 1;
ctx._source.recent_clicks = ctx._source.recent_clicks + 1.0;
ctx._source.last_clicked_at_ms = params.now_ms;
ctx._source.last_clicked_at = params.now_iso;

double decayHours = (params.now_ms - prevLast) / 3600000.0;
double decay = decayHours * params.decay_per_hour;
ctx._source.ranking_score = Math.log(ctx._source.clicks_total + 1.0) + (ctx._source.recent_clicks * 0.7) - decay;
"""

DECAY_SCRIPT = """if (ctx._source == null) { ctx._source = new HashMap(); }
if (!ctx._source.containsKey('clicks_total') || ctx._source.clicks_total == null) { ctx._source.clicks_total = 0; }
if (!ctx._source.containsKey('recent_clicks') || ctx._source.recent_clicks == null) { ctx._source.recent_clicks = 0.0; }

ctx._source.recent_clicks = ctx._source.recent_clicks * params.recent_click_multiplier;
if (ctx._source.recent_clicks < 0.01) { ctx._source.recent_clicks = 0.0; }

long last = (ctx._source.containsKey('last_clicked_at_ms') && ctx._source.last_clicked_at_ms != null)
    ? ctx._source.last_clicked_at_ms
    : params.now_ms;

double decayHours = (params.now_ms - last) / 3600000.0;
double decay = decayHours * params.decay_per_hour;
ctx._source.ranking_score = Math.log(ctx._source.clicks_total + 1.0) + (ctx._source.recent_clicks * 0.7) - decay;
"""


def _status_key(session_key: str) -> str:
    return f"seo:status:{session_key}"

def _snapshot_key(session_key: str) -> str:
    return f"seo:snapshot:{session_key}"

def _build_status(state: str, website: Optional[str] = None, **extra: object) -> dict:
    return {
        "state": state,
        "website": website,
        "pages_indexed": int(extra.get("pages_indexed") or 0),
        "pages_failed": int(extra.get("pages_failed") or 0),
        "message": extra.get("message") or "",
        "last_updated": timezone.now().isoformat(),
    }

def _reset_status(session_key: str) -> None:
    cache.set(_status_key(session_key), [], timeout=3600)
    cache.set(_snapshot_key(session_key), _build_status("Idle"), timeout=3600)

def _record_status(session_key: str, message: str, context: Optional[dict] = None) -> None:
    if not session_key:
        return

    entry = {"message": message, "timestamp": timezone.now().isoformat()}
    if context:
        entry.update(context)

    history = cache.get(_status_key(session_key), [])
    history.append(entry)
    cache.set(_status_key(session_key), history[-100:], timeout=3600)

    if context:
        state = context.get("state", "Running")
        website = context.get("website")

        clean = dict(context)
        clean.pop("state", None)
        clean.pop("website", None)
        clean.pop("message", None)   # ✅ IMPORTANT: avoid duplicate keyword

        snap = _build_status(state, website, **clean, message=message)
        cache.set(_snapshot_key(session_key), snap, timeout=3600)



@login_required
@require_http_methods(["GET"])
def website_crawl(request: HttpRequest):
    form = WebsiteCrawlForm(initial={"max_pages": 200, "same_domain_only": True})
    current = None
    if request.session.session_key:
        current = cache.get(_snapshot_key(request.session.session_key))
    return render(request, "seo/website_crawl.html", {"form": form, "current_status": current or _build_status("Idle", message="Waiting…")})

@login_required
@require_http_methods(["POST"])
def website_start(request: HttpRequest):
    if not request.session.session_key:
        request.session.create()
    session_key = request.session.session_key
    _reset_status(session_key)

    form = WebsiteCrawlForm(request.POST)
    if not form.is_valid():
        return render(request, "seo/website_crawl.html", {"form": form, "current_status": _build_status("Error", message="Invalid form")}, status=400)

    start_url = form.cleaned_data["url"]
    max_pages = form.cleaned_data.get("max_pages") or 200
    same_domain_only = bool(form.cleaned_data.get("same_domain_only"))

    run = WebsiteCrawlRun.objects.create(
        start_url=start_url,
        max_pages=max_pages,
        same_domain_only=same_domain_only,
        status="Running",
        started_at=timezone.now(),
    )

    def cb(msg: str, ctx: dict):
        _record_status(session_key, msg, ctx)
        # best-effort persist counters
        WebsiteCrawlRun.objects.filter(id=run.id).update(
            pages_indexed=int(ctx.get("pages_indexed") or 0),
            pages_failed=int(ctx.get("pages_failed") or 0),
            status=str(ctx.get("state") or "Running"),
            message=str(ctx.get("message") or ""),
            completed_at=timezone.now() if ctx.get("state") in {"Completed", "Error"} else None,
        )

    _record_status(session_key, "Queued website crawl", {"state": "Running", "website": start_url, "pages_indexed": 0, "pages_failed": 0})
    run_crawl_in_background(start_url, max_pages=max_pages, same_domain_only=same_domain_only, status_cb=cb)

    return redirect("website_crawl")

@login_required
@require_http_methods(["GET"])
def website_status(request: HttpRequest) -> JsonResponse:
    if not request.session.session_key:
        request.session.create()  # ✅ ensure session exists for polling
    session_key = request.session.session_key

    return JsonResponse({
        "messages": cache.get(_status_key(session_key), []),
        "current_status": cache.get(_snapshot_key(session_key), _build_status("Idle")),
    })


def _build_search_body(q: str) -> dict:
    return {
        "query": {
            "multi_match": {
                "query": q,
                "fields": ["title^3", "h1^2", "meta_description^1.5", "content"],
            }
        },
        "highlight": {"fields": {"content": {}}},
        "sort": [
            {"ranking_score": {"order": "desc", "missing": "_last"}},
            {"_score": {"order": "desc"}},
        ],
    }

@login_required
@require_http_methods(["GET"])
def search_page(request: HttpRequest):
    form = SearchForm(request.GET or None)
    results = []
    q = ""
    if form.is_valid():
        q = form.cleaned_data["q"]
        size = form.cleaned_data.get("size") or 10
        results = _do_search(q, size=size)
    return render(request, "seo/search.html", {"form": form, "q": q, "results": results})


def _do_search(q: str, size: int = 10):
    es = get_es()
    ensure_indices(es)
    resp = es.search(index=ELASTICSEARCH_INDEX, body=_build_search_body(q), size=size)

    out = []
    for hit in resp.get("hits", {}).get("hits", []):
        src = hit.get("_source", {})
        highlight = hit.get("highlight", {}).get("content", [])
        snippet = highlight[0] if highlight else (src.get("summary") or src.get("content", "")[:200])

        # ---- FIX: always provide ranking_score ----
        rank = src.get("ranking_score")
        if rank is None:
            clicks_total = int(src.get("clicks_total") or 0)
            recent_clicks = float(src.get("recent_clicks") or 0.0)
            last_ms = src.get("last_clicked_at_ms")
            rank = compute_ranking_score(clicks_total, recent_clicks, last_ms)

        out.append({
            "url": src.get("url", ""),
            "title": src.get("title", "") or src.get("url", ""),
            "snippet": snippet,
            "score": float(hit.get("_score") or 0.0),
            "ranking_score": round(float(rank or 0.0), 4),   # ✅ ADD THIS

            "h1": src.get("h1"),
            "meta_description": src.get("meta_description"),
            "crawled_at": src.get("crawled_at"),
            "content_length": src.get("content_length"),
        })

    return out


@login_required
@require_http_methods(["GET"])
def api_search(request: HttpRequest) -> JsonResponse:
    q = (request.GET.get("q") or "").strip()
    if not q:
        return JsonResponse({"results": []})
    try:
        size = int(request.GET.get("size") or 10)
    except ValueError:
        size = 10
    return JsonResponse({"results": _do_search(q, size=size)})

@login_required
@require_http_methods(["POST"])
def api_track_click(request: HttpRequest) -> JsonResponse:
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        return HttpResponseBadRequest("Invalid JSON")
    url = (payload.get("url") or "").strip()
    if not url:
        return HttpResponseBadRequest("url is required")

    es = get_es()
    ensure_indices(es)

    now_iso = datetime.now(dt_timezone.utc).isoformat()
    now_ms = current_time_ms()

    es.index(
        index=CLICK_EVENTS_INDEX,
        document={"url": url, "user_id": payload.get("user_id"), "clicked_at": now_iso, "metadata": payload.get("metadata") or {}},
    )

    script = {
        "source": CLICK_UPDATE_SCRIPT,
        "lang": "painless",
        "params": {"now_ms": now_ms, "now_iso": now_iso, "decay_per_hour": RANKING_DECAY_PER_HOUR},
    }

    upsert_doc = {
        "url": url,
        "title": url,
        "summary": "",
        "content": "",
        "clicks_total": 1,
        "recent_clicks": 1.0,
        "last_clicked_at": now_iso,
        "last_clicked_at_ms": now_ms,
        "ranking_score": compute_ranking_score(1, 1.0, now_ms, now_ms=now_ms),
    }

    es.update(
        index=ELASTICSEARCH_INDEX,
        id=url,
        script=script,
        upsert=upsert_doc,
        refresh="wait_for",
    )

    return JsonResponse({"status": "tracked", "url": url})


def apply_decay() -> None:
    es = get_es()
    ensure_indices(es)
    now_ms = current_time_ms()
    es.update_by_query(
        index=ELASTICSEARCH_INDEX,
        body={
            "query": {"match_all": {}},
            "script": {
                "source": DECAY_SCRIPT,
                "lang": "painless",
                "params": {
                    "recent_click_multiplier": RECENT_CLICK_DECAY_MULTIPLIER,
                    "now_ms": now_ms,
                    "decay_per_hour": RANKING_DECAY_PER_HOUR,
                },
            },
        },
        conflicts="proceed",
        refresh=True,
    )
