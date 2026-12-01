"""Đưa vector keyframe, đối tượng (object detection) và vector caption vào Qdrant.

Khác BE cũ: mỗi lần chạy KHÔNG xoá vector của model khác trên cùng 1 điểm
(điểm đã có -> update_vectors, chưa có -> upsert), nên ingest từng phần / từng model an toàn.
"""

import csv
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    PayloadSchemaType,
    PointStruct,
    PointVectors,
    SetPayload,
    SetPayloadOperation,
    VectorParams,
)
from tqdm import tqdm

from app.core.config import CAPTION_ASPECT_KEYS, CAPTION_EMBEDDING_DIM, VISION_MODELS, Settings
from app.ingestion.common import VideoFilter, batched, logger
from app.search.filters import point_id


# ---------------------------------------------------------------- collection
def ensure_collection(
    client: QdrantClient, name: str, vector_sizes: dict[str, int], recreate: bool = False
) -> None:
    if client.collection_exists(name):
        if not recreate:
            info = client.get_collection(name)
            existing = info.config.params.vectors or {}
            missing = [v for v in vector_sizes if v not in existing]
            if missing:
                logger.warning(
                    "Collection '%s' thiếu vector %s. Chạy lại với --recreate để tạo đủ.", name, missing
                )
            return
        logger.info("Xoá collection '%s'...", name)
        client.delete_collection(name)
    logger.info("Tạo collection '%s' với vector: %s", name, list(vector_sizes))
    client.create_collection(
        collection_name=name,
        vectors_config={v: VectorParams(size=size, distance=Distance.COSINE) for v, size in vector_sizes.items()},
    )
    for field, schema in (
        ("video_id", PayloadSchemaType.KEYWORD),
        ("keyframe_idx", PayloadSchemaType.INTEGER),
    ):
        try:
            client.create_payload_index(name, field_name=field, field_schema=schema)
        except Exception as exc:
            logger.warning("Không tạo được payload index %s: %s", field, exc)


def _existing_ids(client: QdrantClient, collection: str, ids: list[str]) -> set[str]:
    records = client.retrieve(collection_name=collection, ids=ids, with_payload=False, with_vectors=False)
    return {str(r.id) for r in records}


# ---------------------------------------------------------------- vector keyframe
def _read_map_frames(video_id: str, map_dirs: list[Path]) -> list[int] | None:
    for map_dir in map_dirs:
        for stem in (video_id, f"{video_id}_map"):
            path = map_dir / f"{stem}.csv"
            if path.is_file():
                with path.open(encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    column = next((c for c in ("frame_idx", "FrameID") if c in (reader.fieldnames or [])), None)
                    if column is None:
                        return None
                    return [int(float(row[column])) for row in reader]
    return None


def _load_pt(path: Path) -> list[float]:
    import torch

    tensor = torch.load(path, map_location="cpu", weights_only=True)
    return tensor.detach().float().reshape(-1).numpy().tolist()


def _video_sources(settings: Settings, model: str, video_filter: VideoFilter) -> dict[str, Path]:
    """Thư mục <model>/<video_id>/keyframe_*.pt hoặc file <model>/<video_id>.npy."""
    sources: dict[str, Path] = {}
    for emb_dir in settings.embedding_dirs:
        model_dir = emb_dir / model
        if not model_dir.is_dir():
            continue
        for path in sorted(model_dir.iterdir()):
            video_id = path.name if path.is_dir() else path.stem
            if path.is_file() and path.suffix != ".npy":
                continue
            if video_id not in sources and video_filter(video_id):
                sources[video_id] = path
    return sources


def _load_video_vectors(
    video_id: str, source: Path, dim: int, settings: Settings, pool: ThreadPoolExecutor
) -> dict[int, list[float]]:
    if source.is_dir():
        files = []
        for name in os.listdir(source):
            if name.startswith("keyframe_") and name.endswith(".pt"):
                try:
                    files.append((int(name[9:-3]), source / name))
                except ValueError:
                    continue
        vectors = dict(zip([f for f, _ in files], pool.map(_load_pt, [p for _, p in files])))
    else:
        frames = _read_map_frames(video_id, settings.map_dirs)
        arr = np.load(source)
        if frames is None or len(frames) != len(arr):
            logger.warning("Bỏ qua %s: không có file map khớp số dòng", source)
            return {}
        vectors = {frame: arr[i].astype(float).tolist() for i, frame in enumerate(frames)}
    return {frame: vec for frame, vec in vectors.items() if len(vec) == dim}


def ingest_vision(
    client: QdrantClient,
    settings: Settings,
    video_filter: VideoFilter,
    models: list[str] | None = None,
    recreate: bool = False,
    batch_size: int = 256,
) -> None:
    collection = settings.qdrant_collection_name
    ensure_collection(client, collection, VISION_MODELS, recreate=recreate)

    available = [
        m for m in VISION_MODELS if any((d / m).is_dir() for d in settings.embedding_dirs)
    ]
    chosen = [m for m in (models or available) if m in available]
    if not chosen:
        logger.warning("Không có thư mục embedding nào cho %s", models or list(VISION_MODELS))
        return
    logger.info("Model sẽ ingest: %s", chosen)

    with ThreadPoolExecutor(max_workers=8) as pool:
        for model in chosen:
            dim = VISION_MODELS[model]
            sources = _video_sources(settings, model, video_filter)
            inserted = updated = 0
            for video_id, source in tqdm(sources.items(), desc=f"Vector [{model}]", unit="video"):
                vectors = _load_video_vectors(video_id, source, dim, settings, pool)
                for batch in batched(sorted(vectors.items()), batch_size):
                    ids = [point_id(video_id, frame) for frame, _ in batch]
                    existing = _existing_ids(client, collection, ids)
                    updates, inserts = [], []
                    for (frame, vec), pid in zip(batch, ids):
                        if pid in existing:
                            updates.append(PointVectors(id=pid, vector={model: vec}))
                        else:
                            inserts.append(
                                PointStruct(
                                    id=pid,
                                    vector={model: vec},
                                    payload={"video_id": video_id, "keyframe_idx": frame},
                                )
                            )
                    if updates:
                        client.update_vectors(collection_name=collection, points=updates, wait=True)
                        updated += len(updates)
                    if inserts:
                        client.upsert(collection_name=collection, points=inserts, wait=True)
                        inserted += len(inserts)
            logger.info("[%s] thêm mới %d điểm, cập nhật %d điểm", model, inserted, updated)


# ---------------------------------------------------------------- object detection
def _object_payload(json_path: Path) -> tuple[str, int, dict[str, Any]] | None:
    try:
        data = json.loads(json_path.read_text(encoding="utf-8"))
    except Exception as exc:
        logger.error("Lỗi đọc %s: %s", json_path, exc)
        return None
    image_path = data.get("image_path", "")
    if image_path:
        parent = Path(image_path).parent.name
        video_id = parent if parent and parent != "." else data.get("video_id")
    else:
        video_id = json_path.parent.name or data.get("video_id")
    frame = data.get("keyframe_index")
    if not video_id or frame is None:
        return None
    return (
        video_id,
        int(frame),
        {
            "objects": data.get("object_names", []),
            "has_objects": data.get("has_objects", False),
            "num_detections": data.get("num_detections", 0),
            "class_counts": data.get("class_counts", {}),
        },
    )


def ingest_objects(client: QdrantClient, settings: Settings, video_filter: VideoFilter) -> None:
    """Gắn danh sách đối tượng vào payload của điểm keyframe (phải ingest vector trước)."""
    root = settings.object_detection_dir
    if not root.is_dir():
        logger.warning("Không có thư mục %s", root)
        return
    collection = settings.qdrant_collection_name
    if not client.collection_exists(collection):
        logger.error("Chưa có collection '%s': chạy ingest vision trước", collection)
        return

    files: list[Path] = []
    for folder in sorted(root.iterdir()):
        if folder.is_dir() and video_filter(folder.name):
            files.extend(folder.glob("*.json"))
        elif folder.is_file() and folder.suffix == ".json":
            files.append(folder)

    updated = skipped = 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        for batch in tqdm(list(batched(files, 500)), desc="Đối tượng", unit="lô"):
            parsed = [p for p in pool.map(_object_payload, batch) if p is not None]
            parsed = [p for p in parsed if video_filter(p[0])]
            ids = [point_id(vid, frame) for vid, frame, _ in parsed]
            existing = _existing_ids(client, collection, ids) if ids else set()
            operations = [
                SetPayloadOperation(set_payload=SetPayload(payload=payload, points=[pid]))
                for (_, _, payload), pid in zip(parsed, ids)
                if pid in existing
            ]
            skipped += len(parsed) - len(operations)
            if operations:
                client.batch_update_points(collection_name=collection, update_operations=operations)
                updated += len(operations)
    logger.info("Đối tượng: cập nhật %d điểm, bỏ qua %d (chưa có vector)", updated, skipped)


# ---------------------------------------------------------------- caption
def ingest_caption_vectors(
    client: QdrantClient, settings: Settings, video_filter: VideoFilter, recreate: bool = False
) -> None:
    """data/caption_embedding/<video_id>.pt (+ data/caption/<video_id>.json) -> collection caption."""
    emb_dir = settings.caption_embedding_dir
    if not emb_dir.is_dir():
        logger.warning("Không có thư mục %s: bỏ qua vector caption", emb_dir)
        return
    import torch

    collection = settings.qdrant_shot_caption_collection_name
    ensure_collection(
        client, collection, {aspect: CAPTION_EMBEDDING_DIM for aspect in CAPTION_ASPECT_KEYS}, recreate=recreate
    )

    files = [f for f in sorted(emb_dir.glob("*.pt")) if video_filter(f.stem)]
    total = 0
    for pt_file in tqdm(files, desc="Vector caption", unit="video"):
        try:
            data = torch.load(pt_file, map_location="cpu")
        except Exception as exc:
            logger.error("Lỗi đọc %s: %s", pt_file, exc)
            continue
        video_id = data.get("video_id", pt_file.stem)
        num = data.get("total_shots", 0)
        shot_indices = data.get("shot_indices", list(range(num)))
        starts = data.get("start_frames", [0] * num)
        ends = data.get("end_frames", [0] * num)
        reps = data.get("representative_frames", [0] * num)
        embeddings = data.get("embeddings", {})

        shots_json: dict[int, dict] = {}
        cap_file = settings.caption_dir / f"{video_id}.json"
        if cap_file.is_file():
            try:
                for shot in json.loads(cap_file.read_text(encoding="utf-8")).get("shots", []):
                    shots_json[shot["shot_idx"]] = shot
            except Exception as exc:
                logger.warning("Lỗi đọc caption %s: %s", cap_file, exc)

        points = []
        for i in range(num):
            vectors = {a: embeddings[a][i].tolist() for a in CAPTION_ASPECT_KEYS if a in embeddings}
            if not vectors:
                continue
            s_idx = shot_indices[i]
            shot = shots_json.get(s_idx, {})
            points.append(
                PointStruct(
                    id=point_id(video_id, s_idx),
                    vector=vectors,
                    payload={
                        "video_id": video_id,
                        "shot_idx": s_idx,
                        "start_frame": starts[i],
                        "end_frame": ends[i],
                        "representative_frame": reps[i],
                        "keyframe_idx": reps[i],
                        "start_sec": shot.get("start_sec"),
                        "end_sec": shot.get("end_sec"),
                        "caption_text": shot.get("caption_text", ""),
                        "aspects": shot.get("aspects", {}),
                        "ocr_detected": shot.get("ocr_detected", []),
                        "audio_transcript": shot.get("audio_transcript", ""),
                    },
                )
            )
        for batch in batched(points, 200):
            client.upsert(collection_name=collection, points=batch, wait=True)
            total += len(batch)
    logger.info("Vector caption: %d shot", total)
