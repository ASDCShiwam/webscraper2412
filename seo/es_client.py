from elasticsearch import Elasticsearch

from .config import (
    ELASTICSEARCH_URL,
    ELASTICSEARCH_USER,
    ELASTICSEARCH_PASSWORD,
    ELASTICSEARCH_VERIFY_CERTS,
    REQUEST_TIMEOUT,
)

def get_es() -> Elasticsearch:
    """
    IIS + local safe ES client.

    - Supports https://localhost:9200 with security enabled
    - Uses basic_auth from env/.env
    - verify_certs=False for self-signed offline setups
    """
    return Elasticsearch(
        ELASTICSEARCH_URL,
        basic_auth=(ELASTICSEARCH_USER, ELASTICSEARCH_PASSWORD) if ELASTICSEARCH_PASSWORD else None,
        verify_certs=ELASTICSEARCH_VERIFY_CERTS,
        request_timeout=REQUEST_TIMEOUT if REQUEST_TIMEOUT else 30,
        retry_on_timeout=True,
        max_retries=3,
    )
