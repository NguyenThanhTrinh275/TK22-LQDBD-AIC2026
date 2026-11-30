from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# config.py -> core -> app -> BE -> thư mục gốc dự án
ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_DIR / ".env", extra="ignore")

    # Dữ liệu
    data_dir: Path = Path("data")
    extra_data_dirs: str = ""
    # true -> tính timeMs theo file data/maps/*.csv; false -> frame / fps (giống BE cũ)
    use_pts_maps: bool = False

    # Qdrant
    qdrant_host_url: str = "http://localhost:6333"
    qdrant_collection_name: str = "video_frames"
    
    
    # qdrant_shot_caption_collection_name: str = "shot_captions"

    # Elasticsearch
    es_host_url: str = "http://localhost:9200"
    es_ocr_index_name: str = "ocr_frames"
    es_transcript_index_name: str = "transcript_segments"
    
    
    # es_caption_index_name: str = "shot_captions"

    # DRES
    dres_base_url: str = "https://eventretrieval.one"
    dres_request_timeout_seconds: float = 10.0
    dres_default_username: str = "team_197"
    dres_default_password: SecretStr = SecretStr("")
    dres_cookie_secure: bool = False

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
    def shot_dir(self) -> Path:
        return self.data_root / "shot"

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


@lru_cache
def get_settings() -> Settings:
    return Settings()