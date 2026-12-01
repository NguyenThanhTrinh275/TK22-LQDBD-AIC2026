# Hệ Thống Truy Vấn Video Đa Phương Thức — AIC 2026

Hệ thống truy vấn video tương tác đa phương thức (**Multimodal Video Retrieval System**) được nghiên cứu và phát triển bởi Team **TK22-LQDBD** phục vụ cuộc thi **AI Challenge TP. Hồ Chí Minh 2026**.

Hệ thống được thiết kế để giải quyết các bài toán cốt lõi của cuộc thi với thời gian phản hồi nhanh:
- **Textual Known-Item Search (KIS):** Định vị chính xác video và keyframe mô tả sự kiện/cảnh quay từ câu truy vấn ngôn ngữ tự nhiên.
- **Visual Question Answering (QA):** Tìm kiếm phân cảnh chứa câu trả lời và trích xuất thông tin trực quan (màu sắc, số lượng, chữ viết, hành động).
- **Temporal Action/Event Retrieval (TRAKE):** Truy vấn chuỗi hành động diễn ra tuần tự theo thời gian ($E_1 \rightarrow E_2 \rightarrow \dots \rightarrow E_k$) trong cùng một video.

---

## 🛠️ Quy Trình Xử Lý Dữ Liệu Video (Preprocessing Pipeline)

Dữ liệu video được xử lý offline qua 6 bước để chuẩn bị nguồn dữ liệu cho việc truy vấn:

| STT | Nguồn Dữ Liệu | Thuật Toán & Mô Hình Sử Dụng | Script / Notebook | Đầu Ra |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **Trích xuất Keyframe & Tạo Embedding** | • **Keyframe:** Thuật toán so khớp độ tương đồng (similarity score) giữa các frame liên tiếp (không phụ thuộc vào shot detection).<br>• **Vision Embedding:** **SigLIP2** (`google/siglip2-giant-opt-patch16-384`, 1536d) và **Qwen3-VL-Embedding-2B** (2048d) hỗ trợ tiếng Việt trực tiếp. | `notebooks/aic2026-qwen3-vl-embedding.ipynb` | Keyframe ảnh (`.webp`) và vector ngữ nghĩa của từng keyframe. |
| **2** | **Shot Detection** | **AutoShot** (Mô hình phân đoạn ranh giới cảnh quay). | `notebooks/autoshot-aic.ipynb` | Các phân cảnh quay trong video `[t_start, t_end]`. |
| **3** | **Scene Text (OCR)** | **PP-OCRv6** kết hợp **PaddleOCR-VL-1.6**. | `notebooks/aic2026-paddleocr-v6.ipynb` | Văn bản và vị trí (bounding box) xuất hiện trong khung hình. |
| **4** | **Audio Transcript** | **OpenAI Whisper** (Mô hình nhận dạng giọng nói tự động). | `notebooks/aic2026-whisper.ipynb` | Lời thoại kèm mốc thời gian `[start_time, end_time]`. |
| **5** | **Object Detection** | **YOLOE-26L** (Mô hình Open-Vocabulary Object Detection). | `notebooks/aic2026-yoloe-26l.ipynb` | Danh sách nhãn và số lượng đối tượng trong từng khung hình. |
| **6** | **Shot Captioning** | **Gemini 2.5 Flash Lite** (via Vertex AI) mô tả cảnh + **Qwen3-Embedding-0.6B** (1024d) tạo vector mô tả. | `data_processor/caption`<br>`notebooks/aic2026-qwen3-embedding.ipynb` | Đoạn văn mô tả chi tiết và vector ngữ nghĩa của phân cảnh. |

---

## 🔍 Cơ Chế Truy Vấn Cho Mỗi Nguồn Dữ Liệu (Retrieval Mechanisms)

### 1. Text-Keyframe Similarity
- Câu truy vấn được mã hóa bằng Text Encoder (**SigLIP2** hoặc **Qwen3-VL-Embedding-2B**, cả hai đều hỗ trợ tốt tiếng Việt).
- Hệ thống gửi vector truy vấn tới **Qdrant** để tìm kiếm láng giềng gần nhất (Cosine Similarity) với các vector keyframe đã lưu.
- Điểm số được chuẩn hóa và có thể kết hợp (fusion) điểm giữa các mô hình.

### 2. Text-Shot Caption Similarity
- Câu truy vấn được tìm kiếm đối chiếu với mô tả của các phân cảnh:
  - **Dense Semantic Search:** Mã hóa truy vấn bằng **Qwen3-Embedding** và tìm kiếm vector trên các khía cạnh mô tả shot trong Qdrant.
  - **Lexical BM25 Search:** Tìm kiếm từ khóa chính xác trên toàn bộ văn bản caption lưu tại Elasticsearch.
- Điểm số tương đồng của caption được kết hợp cùng điểm keyframe để tăng độ chính xác cho các câu truy vấn miêu tả hành động chi tiết.

### 3. OCR / Transcript / Object Detection Filter
Các bộ lọc điều kiện được áp dụng đồng thời (AND logic) để lọc bớt các kết quả không phù hợp:
- **Bộ lọc OCR:** Tìm kiếm chuỗi ký tự trên Elasticsearch trong khoảng thời gian quanh keyframe ($\pm 5$ giây) hoặc toàn video.
- **Bộ lọc Transcript:** Tìm kiếm lời thoại qua kết quả Whisper trong khoảng thời gian quanh keyframe ($\pm 2$ giây).
- **Bộ lọc Object Detection:** Lọc trực tiếp trên payload của Qdrant theo nhãn đối tượng và số lượng đối tượng tối thiểu/tối đa trong khung hình (ví dụ: `person >= 2`).

### 4. Thuật toán Temporal Search (Cho chuỗi sự kiện TRAKE)
- Áp dụng khi tìm kiếm chuỗi hành động diễn ra tuần tự ($E_1 \rightarrow E_2 \rightarrow \dots \rightarrow E_k$):
  1. Tìm kiếm độc lập từng sự kiện $E_i$ để lấy danh sách ứng viên keyframe.
  2. Dùng thuật toán **Depth-First Search (DFS)** duyệt theo từng video để tìm chuỗi frame thỏa mãn:
     - Thời gian tăng dần nghiêm ngặt: $t_1 < t_2 < \dots < t_k$.
     - Khoảng cách giữa 2 sự kiện liên tiếp không vượt quá ngưỡng: $0 < \Delta \text{frame} \le \texttt{MAX\_FRAME\_GAP}$ (mặc định 2000 frame).
  3. Xếp hạng chuỗi ứng viên theo điểm tương đồng trung bình của các sự kiện.
  4. Hỗ trợ gom nhóm theo shot (Group Shots) hoặc theo video (Group Video) để tránh trùng lặp khung hình.

---

## 💻 Công Nghệ Sử Dụng (Tech Stack)

| Thành Phần | Công Nghệ | Vai Trò & Chức Năng |
| :--- | :--- | :--- |
| **Vector Database** | **Qdrant** | • Lưu vision embedding của keyframe (`SigLIP2`, `Qwen3_VL_Embedding`).<br>• Payload lưu nhãn và số lượng đối tượng từ Object Detection.<br>• Lưu shot caption embedding (có quantize int4 để giảm dung lượng bộ nhớ). |
| **Text Search Engine** | **Elasticsearch 8.15** | • Lưu dữ liệu văn bản OCR và audio transcript.<br>• Tìm kiếm toàn văn bản (full-text search) bằng thuật toán BM25 và fuzzy match. |
| **Backend API** (`BE/`) | **FastAPI + Uvicorn** | • Xây dựng RESTful API cho ứng dụng web và điều phối các luồng truy vấn.<br>• Tích hợp DRES Client để đăng nhập và nộp bài trực tiếp lên hệ thống thi.<br>• CLI ingest dữ liệu vào Qdrant / Elasticsearch. |
| **Frontend** (`FE/`) | **React + TypeScript + Vite** | • Giao diện tìm kiếm, xem video, kho video, nộp bài KIS / Q&A / TRAKE. |
| **Containerization** | **Docker & Docker Compose** | • Chạy `qdrant`, `elasticsearch` (và BE nếu muốn) bằng `BE/docker-compose.yml`. |

---

## 🚀 Hướng Dẫn Chạy Ứng Dụng

Chi tiết cấu hình, ingest và API: xem [BE/README.md](BE/README.md).

### 1. Chuẩn bị File Cấu Hình

Tạo file cấu hình `.env` (ở thư mục gốc, BE đọc file này) từ file mẫu:
```bash
cp .env.example .env
```

Chỉnh sửa thông tin tài khoản DRES trong file `.env`:
```env
DRES_BASE_URL=https://eventretrieval.one
DRES_DEFAULT_USERNAME=team_197
DRES_DEFAULT_PASSWORD=mat_khau_cua_doi
DRES_COOKIE_SECURE=false
# Model text nạp khi khởi động (GPU 8GB không chứa nổi cả 3 model)
TEXT_ENCODERS=SigLIP2,Qwen3_Embedding
```

### 2. Khởi Chạy Qdrant & Elasticsearch
```bash
cd BE
docker compose up -d qdrant elasticsearch      # máy ít RAM: ES_HEAP=1g docker compose up -d qdrant elasticsearch
docker compose ps
```

### 3. Ingest Dữ Liệu
```bash
cd BE
uv run python -m app.ingestion all --videos L21   # chỉ ingest họ video L21 để thử
uv run python -m app.ingestion all                # ingest toàn bộ
```

### 4. Chạy Backend & Frontend
```bash
# Backend: http://localhost:8001 (tài liệu API: http://localhost:8001/docs)
cd BE
uv run fastapi dev app/main.py --port 8001

# Frontend (terminal khác): mở trình duyệt tại http://localhost:5173
cd FE
npm install
npm run dev
```

Kiểm tra trạng thái model, Qdrant, Elasticsearch: `curl http://localhost:8001/api/health`.

### 5. Chạy Truy Vấn Qua CLI (BE phải đang chạy)
```bash
python3 skills/aic-video-retrieval/scripts/query_runner.py --type kis --query "người đi xe máy" --limit 10
```

### 6. Chạy Cả BE Trong Docker (Tuỳ chọn)
```bash
cd BE
docker compose up -d --build     # BE ở http://localhost:8001
docker compose logs -f be
docker compose down              # dừng tất cả
```
