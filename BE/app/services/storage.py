"""Kiểm tra Qdrant / Elasticsearch đang chạy và đã có dữ liệu chưa (dùng cho /api/health)."""

import logging
from typing import Any

from elasticsearch import Elasticsearch
from qdrant_client import QdrantClient

logger = logging.getLogger(__name__)


def short_error(exc: Exception) -> str:
    text = str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__
    return text[:200]


def qdrant_status(client: QdrantClient, collections: list[str]) -> dict[str, Any]:
    try:
        existing = {c.name for c in client.get_collections().collections}
    except Exception as exc:
        return {"connected": False, "error": short_error(exc)}
    result: dict[str, Any] = {"connected": True, "collections": {}}
    for name in collections:
        if name not in existing:
            result["collections"][name] = None
            continue
        try:
            result["collections"][name] = client.count(name, exact=False).count
        except Exception as exc:
            result["collections"][name] = short_error(exc)
    return result


def es_status(client: Elasticsearch, indexes: list[str]) -> dict[str, Any]:
    try:
        es = client.options(request_timeout=3)
        es.info()
    except Exception as exc:
        return {"connected": False, "error": short_error(exc)}
    result: dict[str, Any] = {"connected": True, "indexes": {}}
    for name in indexes:
        try:
            if not es.indices.exists(index=name):
                result["indexes"][name] = None
                continue
            result["indexes"][name] = es.count(index=name)["count"]
        except Exception as exc:
            result["indexes"][name] = short_error(exc)
    return result


def print_storage_warnings(qdrant: dict[str, Any], es: dict[str, Any]) -> None:
    """In cảnh báo lúc khởi động: chưa chạy Docker hoặc chưa ingest."""
    if not qdrant.get("connected"):
        logger.warning("Không kết nối được Qdrant: %s", qdrant.get("error"))
    else:
        for name, count in qdrant["collections"].items():
            if count is None:
                logger.warning("Qdrant chưa có collection '%s' -> hãy chạy ingest", name)
    if not es.get("connected"):
        logger.warning("Không kết nối được Elasticsearch: %s", es.get("error"))
    else:
        for name, count in es["indexes"].items():
            if count is None:
                logger.warning("Elasticsearch chưa có index '%s' -> hãy chạy ingest", name)
