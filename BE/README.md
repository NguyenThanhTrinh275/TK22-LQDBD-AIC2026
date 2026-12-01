# BE mới (FastAPI)

Toàn bộ chức năng của BE cũ (`app.py` + `retrieval_system.py`) viết lại trong `BE/app/`.
FE (`FE/`) gọi BE này qua proxy của Vite (mặc định `http://localhost:8001`).

## Chạy

```bash
# 1. Qdrant + Elasticsearch (dữ liệu lưu ở ../qdrant/storage và ../es_data)
cd BE
docker compose up -d qdrant elasticsearch     # máy ít RAM: ES_HEAP=1g docker compose up -d ...

# 2. Ingest (chỉ 1 phần để test, hoặc bỏ --videos để ingest toàn bộ)
uv run python -m app.ingestion all --videos L21
uv run python -m app.ingestion all

# 3. BE
uv run fastapi dev app/main.py --port 8001

# 4. FE
cd ../FE && npm run dev        # http://localhost:5173
```

BE đọc `../.env` (thư mục gốc dự án). Các biến hay dùng:

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `TEXT_ENCODERS` | `SigLIP2,Qwen3_Embedding,Qwen3_VL_Embedding` | model text nạp lúc khởi động (nạp nền, API khác dùng được ngay) |
| `DEVICE` | `auto` | `cuda` / `cpu` |
| `DEFAULT_VISION_MODEL` | `SigLIP2` | model khi FE không chọn model |
| `LOAD_ENCODERS_ON_STARTUP` | `true` | `false` = không nạp model (chỉ lọc OCR / lời nói / đối tượng) |
| `USE_PTS_MAPS` | `false` | tính `timeMs` theo `data/maps/*.csv` thay vì frame / fps |
| `AUTO_TRANSLATE_EN_CAPTION` | `false` | dịch câu tiếng Anh sang tiếng Việt khi tìm caption |
| `DRES_BASE_URL`, `DRES_DEFAULT_USERNAME`, `DRES_DEFAULT_PASSWORD` | | DRES (có mật khẩu -> FE tự đăng nhập) |
| `QDRANT_HOST_URL`, `ES_HOST_URL`, `DATA_DIR`, `EXTRA_DATA_DIRS` | | như BE cũ |

GPU 8GB không chứa nổi cả 3 model text cùng lúc (SigLIP2 ~3GB, Qwen3-VL ~3.5GB, Qwen3-Embedding ~2.4GB).
Model nào nạp lỗi thì bị bỏ qua (xem `/api/health` -> `encoders.errors`).

Thử DRES không cần DRES thật: `uv run fastapi run scripts/fake_dres.py --port 8099`
rồi chạy BE với `DRES_BASE_URL=http://localhost:8099 DRES_DEFAULT_PASSWORD=dung`.

## Ingest

```
uv run python -m app.ingestion <mục tiêu...> [--videos L21 L22_V001] [--models SigLIP2] [--recreate]
```

| Mục tiêu | Nguồn | Đích |
|---|---|---|
| `vision` | `data/embedding/<model>/<video>/keyframe_<frame>.pt` (hoặc `<video>.npy` + `data/maps`) | Qdrant `video_frames` |
| `objects` | `data/object_detection/<video>/*.json` | payload của điểm keyframe (chạy sau `vision`) |
| `caption` | `data/caption_embedding/<video>.pt` + `data/caption/<video>.json` | Qdrant `shot_captions` |
| `caption-es` | `data/caption/<video>.json` | ES `shot_captions` (BM25) |
| `ocr` | `data/ocr/{V6,VL1.6}/<video>/keyframe_<frame>.json` | ES `ocr_frames` |
| `transcript` | `data/transcript/<video>.json` | ES `transcript_segments` |
| `catalog` | thư mục video / keyframe | `data/video_metadata.json`, `data/.cache/*` |
| `all` | 6 mục đầu | |

Khác BE cũ: ingest **không xoá** vector của model khác trên cùng điểm, nên chạy nhiều lần / từng phần / từng model đều an toàn.
ID điểm và ID tài liệu giống BE cũ, nên BE cũ và BE mới dùng chung dữ liệu đã ingest.

## API

| Method | Đường dẫn | |
|---|---|---|
| GET | `/api/health` | trạng thái model, Qdrant, Elasticsearch |
| GET | `/api/models` | model ảnh đã nạp |
| POST | `/search` (= `/api/search`) | tìm kiếm (body giống BE cũ, xem `app/schemas/search.py`) |
| POST | `/ocr-search` | tìm chữ OCR |
| GET | `/api/videos`, `/api/video_info/{id}`, `/api/video_keyframes/{id}`, `/api/shot_keyframes/{id}` | danh mục |
| GET | `/video/{file}`, `/keyframes/{video}/keyframe_{frame}.webp` | file video / ảnh |
| | `/api/dres/*` | login, login/default, session, evaluations, evaluation, current-task, submit, logout |

## Cấu trúc

```
app/
  main.py            khởi tạo (lifespan): dữ liệu, Qdrant, ES, model, DRES
  core/config.py     cấu hình (.env)
  api/routes/        system, media, videos, search, dres
  search/            engine.py (thuật toán tìm kiếm), encoders.py, filters.py, text_search.py, ...
  ingestion/         CLI ingest
  services/, clients/, schemas/
```
