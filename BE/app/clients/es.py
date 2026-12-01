from elasticsearch import Elasticsearch


def create_es_client(url: str, timeout: float = 300.0) -> Elasticsearch:
    return Elasticsearch(url, request_timeout=timeout)
