from elasticsearch import Elasticsearch
from elasticsearch import exceptions as es_exceptions

from .config import CLICK_EVENTS_INDEX, ELASTICSEARCH_INDEX


SEO_INDEX_BODY = {
    "settings": {
        "number_of_shards": 1,
        "number_of_replicas": 0,
    },
    "mappings": {
        "properties": {
            "url": {"type": "keyword"},
            "canonical_url": {"type": "keyword"},
            "title": {
                "type": "text",
                "fields": {"raw": {"type": "keyword", "ignore_above": 256}},
            },
            "content": {"type": "text"},
            "summary": {"type": "text"},
            "h1": {"type": "text"},
            "headings_h1": {"type": "text"},
            "headings_h2": {"type": "text"},
            "headings_h3": {"type": "text"},
            "meta_description": {"type": "text"},
            "meta_keywords": {"type": "text"},
            "lang": {"type": "keyword"},
            "crawled_at": {"type": "date"},
            "content_length": {"type": "integer"},
            "clicks_total": {"type": "long"},
            "recent_clicks": {"type": "double"},
            "last_clicked_at": {"type": "date"},
            "last_clicked_at_ms": {"type": "long"},
            "ranking_score": {"type": "double"},
        }
    },
}

CLICK_LOG_INDEX_BODY = {
    "settings": {
        "number_of_shards": 1,
        "number_of_replicas": 0,
    },
    "mappings": {
        "properties": {
            "url": {"type": "keyword"},
            "user_id": {"type": "keyword"},
            "clicked_at": {"type": "date"},
            "metadata": {"type": "object"},
        }
    },
}


def ensure_indices(es: Elasticsearch) -> None:
    """
    Create indices with mappings if they do not exist.

    IIS-safe: Multiple app workers/threads may call this at the same time.
    So we handle the race where another worker creates the index first.
    """

    def _create_if_missing(index_name: str, body: dict) -> None:
        if es.indices.exists(index=index_name):
            return
        try:
            es.indices.create(index=index_name, **body)
        except es_exceptions.BadRequestError as e:
            # Race-condition safe: index created by another thread/worker
            if "resource_already_exists_exception" in str(e):
                return
            raise

    _create_if_missing(ELASTICSEARCH_INDEX, SEO_INDEX_BODY)
    _create_if_missing(CLICK_EVENTS_INDEX, CLICK_LOG_INDEX_BODY)


__all__ = [
    "CLICK_LOG_INDEX_BODY",
    "SEO_INDEX_BODY",
    "ensure_indices",
]
