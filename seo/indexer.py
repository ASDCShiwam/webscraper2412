import hashlib
from elasticsearch import helpers
from loguru import logger

from .config import ELASTICSEARCH_INDEX
from .es_client import get_es
from .index_schemas import ensure_indices
from .ranking import compute_ranking_score, current_time_ms


def make_doc_id(url: str) -> str:
    """
    Stable, unique, URL-safe ES document id.
    Same URL => same _id, so re-crawls overwrite instead of creating duplicates.
    """
    url = (url or "").strip()
    return hashlib.sha1(url.encode("utf-8")).hexdigest()


class Indexer:
    def __init__(self) -> None:
        # IMPORTANT: Use shared ES client config (https + auth + verify_certs)
        self.es = get_es()
        ensure_indices(self.es)

    def _with_click_defaults(self, doc: dict) -> dict:
        doc.setdefault("clicks_total", 0)
        doc.setdefault("recent_clicks", 0.0)
        doc.setdefault("ranking_score", 0.0)
        doc.setdefault("last_clicked_at", None)
        doc.setdefault("last_clicked_at_ms", None)

        if doc.get("ranking_score") in (None, 0.0):
            now_ms = current_time_ms()
            doc["ranking_score"] = compute_ranking_score(
                clicks_total=int(doc.get("clicks_total", 0) or 0),
                recent_clicks=float(doc.get("recent_clicks", 0.0) or 0.0),
                last_clicked_at_ms=doc.get("last_clicked_at_ms"),
                now_ms=now_ms,
            )

        return doc

    def index_document(self, doc: dict) -> None:
        url = (doc.get("url") or "").strip()
        if not url:
            logger.warning("Skipping index_document: missing url")
            return

        logger.info(f"Indexing {url}")
        prepared = self._with_click_defaults(doc)
        doc_id = make_doc_id(url)

        self.es.index(
            index=ELASTICSEARCH_INDEX,
            id=doc_id,
            document=prepared,
        )

    def bulk_index(self, docs: list[dict]) -> None:
        actions = []
        for d in docs:
            url = (d.get("url") or "").strip()
            if not url:
                continue

            actions.append(
                {
                    "_index": ELASTICSEARCH_INDEX,
                    "_id": make_doc_id(url),
                    "_source": self._with_click_defaults(d),
                }
            )

        if actions:
            helpers.bulk(self.es, actions)
