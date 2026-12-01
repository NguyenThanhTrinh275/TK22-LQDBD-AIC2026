from qdrant_client import QdrantClient


def create_qdrant_client(url: str, timeout: float = 60.0) -> QdrantClient:
    """Kết nối Qdrant qua gRPC (nhanh hơn REST). Không kiểm tra phiên bản để khởi động nhanh."""
    return QdrantClient(url=url, prefer_grpc=True, timeout=int(timeout), check_compatibility=False)
