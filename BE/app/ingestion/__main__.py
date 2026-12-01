"""Ingest dữ liệu vào Qdrant + Elasticsearch.

Ví dụ (chạy trong thư mục BE):
    uv run python -m app.ingestion all --videos L21          # chỉ video họ L21 (để test)
    uv run python -m app.ingestion all                       # toàn bộ dữ liệu
    uv run python -m app.ingestion vision --models SigLIP2   # chỉ 1 model
    uv run python -m app.ingestion ocr transcript --recreate # xoá index rồi tạo lại
    uv run python -m app.ingestion catalog                   # quét lại FPS + danh mục video

Mục tiêu: vision, objects, caption, caption-es, ocr, transcript, catalog, all
(all = vision objects caption caption-es ocr transcript).
"""

import argparse
import logging
import time

from app.core.config import get_settings
from app.ingestion.common import VideoFilter, logger

ALL_TARGETS = ["vision", "objects", "caption", "caption-es", "ocr", "transcript"]
TARGETS = [*ALL_TARGETS, "catalog", "all"]


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.ingestion", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("targets", nargs="+", choices=TARGETS)
    parser.add_argument("--videos", nargs="*", default=[], help="tiền tố mã video, ví dụ L21 L22_V001")
    parser.add_argument("--models", nargs="*", default=None, help="model ảnh cho 'vision' (mặc định: mọi model có dữ liệu)")
    parser.add_argument("--recreate", action="store_true", help="xoá collection/index cũ rồi tạo lại")
    parser.add_argument("--batch-size", type=int, default=256)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    for noisy in ("elastic_transport", "httpx"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    settings = get_settings()
    video_filter = VideoFilter(args.videos)
    targets = ALL_TARGETS if "all" in args.targets else [t for t in TARGETS if t in args.targets]
    logger.info("Dữ liệu: %s | video: %s | mục tiêu: %s", settings.data_root, video_filter, targets)

    qdrant = es = None
    if any(t in targets for t in ("vision", "objects", "caption")):
        from app.clients.qdrant import create_qdrant_client

        qdrant = create_qdrant_client(settings.qdrant_host_url, timeout=180)
    if any(t in targets for t in ("ocr", "transcript", "caption-es")):
        from app.clients.es import create_es_client

        es = create_es_client(settings.es_host_url)

    from app.ingestion import es_ingest, qdrant_ingest

    for target in targets:
        started = time.perf_counter()
        logger.info("=== %s ===", target)
        if target == "vision":
            qdrant_ingest.ingest_vision(qdrant, settings, video_filter, args.models, args.recreate, args.batch_size)
        elif target == "objects":
            qdrant_ingest.ingest_objects(qdrant, settings, video_filter)
        elif target == "caption":
            qdrant_ingest.ingest_caption_vectors(qdrant, settings, video_filter, args.recreate)
        elif target == "caption-es":
            es_ingest.ingest_caption_es(es, settings, video_filter, args.recreate)
        elif target == "ocr":
            es_ingest.ingest_ocr(es, settings, video_filter, args.recreate)
        elif target == "transcript":
            es_ingest.ingest_transcript(es, settings, video_filter, args.recreate)
        elif target == "catalog":
            from app.search.keyframe_index import KeyframeIndex
            from app.services.catalog import save_video_catalog, scan_all_videos
            from app.services.video_metadata import generate_video_metadata

            metadata = generate_video_metadata(settings.video_dirs, settings.video_metadata_path)
            videos = scan_all_videos(settings.keyframe_dirs, metadata)
            save_video_catalog(videos, settings.video_catalog_path)
            KeyframeIndex.build(settings.keyframe_dirs, settings.keyframe_index_path)
            logger.info("Danh mục: %d video", len(videos))
        logger.info("Xong %s (%.1fs)", target, time.perf_counter() - started)


if __name__ == "__main__":
    main()
