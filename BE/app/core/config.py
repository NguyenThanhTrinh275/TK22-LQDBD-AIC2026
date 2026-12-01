from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# config.py -> core -> app -> BE -> thư mục gốc dự án
ROOT_DIR = Path(__file__).resolve().parents[3]

# Các model ảnh đã embed keyframe: tên vector trong Qdrant -> số chiều
VISION_MODELS: dict[str, int] = {
    "CLIP": 512,
    "CLIP_H14": 1024,
    "SigLIP": 1152,
    "SigLIP2": 1536,
    "Qwen3_VL_Embedding": 2048,
    "FG_CLIP2": 1152,
}

# Model text dùng cho caption của shot
CAPTION_MODEL = "Qwen3_Embedding"

# Các khía cạnh (aspect) của caption: mỗi khía cạnh là 1 vector trong Qdrant
CAPTION_ASPECT_KEYS = [
    "chu_the_hanh_dong",  # chủ thể & hành động
    "vat_the_dac_diem",  # vật thể & đặc điểm
    "boi_canh_khong_gian",  # bối cảnh
    "chu_logo_man_hinh",  # chữ, logo, màn hình
    "goc_nhin_co_canh",  # góc máy, cỡ cảnh
    "dien_bien_thoi_gian",  # diễn biến theo thời gian
    "tong_the_canh_quay",  # tóm tắt
    "full_caption",  # caption đầy đủ
]
CAPTION_EMBEDDING_DIM = 1024

OCR_SOURCES = ["V6", "VL1.6"]


def _split_list(value: object) -> object:
    """Cho phép viết TEXT_ENCODERS=SigLIP2,Qwen3_Embedding hoặc dạng JSON ["SigLIP2"]."""
    if isinstance(value, str):
        text = value.strip()
        if text.startswith("["):
            import json

            return json.loads(text)
        return [part.strip() for part in text.split(",") if part.strip()]
    return value


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_DIR / ".env", extra="ignore")

    # Dữ liệu
    data_dir: Path = Path("data")
    extra_data_dirs: str = ""
    use_pts_maps: bool = False

    cors_origins: Annotated[list[str], NoDecode] = ["*"]

    # Qdrant
    qdrant_host_url: str = "http://localhost:6333"
    qdrant_collection_name: str = "video_frames"
    qdrant_shot_caption_collection_name: str = "shot_captions"

    # Elasticsearch
    es_host_url: str = "http://localhost:9200"
    es_ocr_index_name: str = "ocr_frames"
    es_transcript_index_name: str = "transcript_segments"
    es_caption_index_name: str = "shot_captions"

    # Tìm kiếm
    device: str = "auto"  # auto | cuda | cpu
    hf_token: SecretStr | None = None
    # Model text nạp khi khởi động (giống TEXT_ENCODERS của BE cũ)
    text_encoders: Annotated[list[str], NoDecode] = [
        "SigLIP2",
        CAPTION_MODEL,
        "Qwen3_VL_Embedding",
    ]
    load_encoders_on_startup: bool = True
    default_vision_model: str = "SigLIP2"
    hnsw_ef_search: int = 64
    max_frame_gap: int = 2000  # khoảng cách tối đa (frame) giữa 2 hành động liên tiếp
    keyframe_search_weight: float = 0.5
    caption_search_weight: float = 0.5
    caption_dense_weight: float = 0.6
    caption_bm25_weight: float = 0.4
    auto_translate_en_caption: bool = False
    # Dịch EN -> VI bằng Gemini (Vertex AI); không có thì dùng deep-translator
    project_id: str = ""
    vertex_location: str = "global"
    model_id: str = "gemini-2.5-flash-lite"

    # DRES
    dres_base_url: str = "https://eventretrieval.one"
    dres_request_timeout_seconds: float = 10.0
    dres_default_username: str = "team_197"
    dres_default_password: SecretStr = SecretStr("")
    dres_cookie_secure: bool = False

    @field_validator("cors_origins", "text_encoders", mode="before")
    @classmethod
    def _parse_list(cls, value: object) -> object:
        return _split_list(value)

    @property
    def data_root(self) -> Path:
        if self.data_dir.is_absolute():
            return self.data_dir
        return ROOT_DIR / self.data_dir

    @property
    def extra_roots(self) -> list[Path]:
        return [Path(part.strip()) for part in self.extra_data_dirs.split(";") if part.strip()]

    def source_dirs(self, name: str) -> list[Path]:
        extra = [root / name for root in self.extra_roots if (root / name).is_dir()]
        return [self.data_root / name, *extra]

    @property
    def cache_dir(self) -> Path:
        return self.data_root / ".cache"

    @property
    def extracted_keyframe_dir(self) -> Path:
        return self.cache_dir / "extracted_keyframes"

    @property
    def video_metadata_path(self) -> Path:
        return self.data_root / "video_metadata.json"

    @property
    def video_catalog_path(self) -> Path:
        return self.cache_dir / "videos_catalog.json"

    @property
    def keyframe_index_path(self) -> Path:
        return self.cache_dir / "keyframe_index.json"

    @property
    def shot_dir(self) -> Path:
        return self.data_root / "shot"

    @property
    def caption_dir(self) -> Path:
        return self.data_root / "caption"

    @property
    def caption_embedding_dir(self) -> Path:
        return self.data_root / "caption_embedding"

    @property
    def object_detection_dir(self) -> Path:
        return self.data_root / "object_detection"

    @property
    def ocr_dir(self) -> Path:
        return self.data_root / "ocr"

    @property
    def transcript_dir(self) -> Path:
        return self.data_root / "transcript"

    @property
    def video_dirs(self) -> list[Path]:
        return self.source_dirs("video")

    @property
    def keyframe_dirs(self) -> list[Path]:
        return self.source_dirs("keyframe")

    @property
    def embedding_dirs(self) -> list[Path]:
        return self.source_dirs("embedding")

    @property
    def map_dirs(self) -> list[Path]:
        return self.source_dirs("maps")

    @property
    def qdrant_collections(self) -> list[str]:
        return [self.qdrant_collection_name, self.qdrant_shot_caption_collection_name]

    @property
    def es_indexes(self) -> list[str]:
        return [self.es_ocr_index_name, self.es_transcript_index_name, self.es_caption_index_name]

    @property
    def resolved_device(self) -> str:
        if self.device != "auto":
            return self.device
        try:
            import torch

            return "cuda" if torch.cuda.is_available() else "cpu"
        except ImportError:
            return "cpu"


@lru_cache
def get_settings() -> Settings:
    return Settings()
