# Session 007: ETL-Service: bỏ Elasticsearch, dùng chung Mongo/Qdrant với AI-Service, API cho CMS, nạp kho tri thức

- **Thời gian:** 2026-12-16 → 12-17. Chạy song song với [session 006](006_2026-12-17_tra-cuu-va-do-luong.md). Session 006 làm tool `search_knowledge` phía AI-Service; session này làm phía ETL ghi dữ liệu.
- **Service:**
  - ETL-Service (`knowledge-ingestion-service/`): sửa code, test, nạp dữ liệu;
  - AI-Service: không sửa code, chỉ đọc Qdrant/Mongo từ container `chatbot_api` để kiểm;
  - Backend: chỉ đọc (vai trò cổng vào).
- **Mục tiêu:**
  - ETL chạy được, bỏ Elasticsearch, ghi đúng chỗ AI-Service đọc;
  - thêm API cho trang CMS quản lý tri thức;
  - nạp tài liệu vào kho.

## Việc đã làm

### 1. Đọc ETL, phát hiện vấn đề
- **Code trên `main` không chạy được:** thiếu `app/main.py`, `schemas/ingest_request.py`, `loaders/base.py` và các `__init__.py`. Bản gốc tìm thấy ở commit `ee878c7` (base của stash trên nhánh `etl-pipeline`).
- **Cấu hình lệch:**
  - `.env` vẫn theo kiểu Elasticsearch (Mongo cổng 27018, db `knowledge_db`), không có `QDRANT_*`;
  - payload Qdrant không có `category`/`status`, dù script setup có tạo index cho chúng.
- **Chưa có gì cho CMS:** chỉ có `POST /v1/ingest/`, file gốc bị xóa sau khi xử lý, nạp lại thì sinh bản trùng.

### 2. Chốt kiến trúc → [ADR 0019](../decisions/0019-backend-la-cong-vao.md), [ADR 0020](../decisions/0020-etl-dung-chung-ha-tang-ai-service-cho-cms.md)
- Người dùng hỏi "theo chuẩn microservice, API gateway đang ở đâu". Trả lời: chưa có gateway riêng; Backend đang làm cổng vào kiểu BFF, kiêm service nghiệp vụ.
- Chốt: **giữ Backend làm cổng vào.** CMS → Backend (kiểm vai trò admin) → ETL bằng `X-Internal-Key`.
- Bỏ Elasticsearch. ETL ghi vào Mongo/Qdrant của AI-Service.
- 6 nhóm tài liệu cố định. Không sửa từng đoạn; muốn sửa thì nạp lại file.
- Giữ `text-embedding-3-small`. Đã tính chi phí nạp cả kho: dưới $0.03 với `small`, khoảng $0.05 với `large`. Đổi model để sau, khi có golden set RAG.

### 3. Sửa ETL (nhánh `feat/cms-api`, chưa commit)
Chi tiết ở `knowledge-ingestion-service/README.md`.
- **Khôi phục** 11 file từ `ee878c7`.
- **Archive** (`git mv` vào `archive/`):
  - `elasticsearch.py`, thư mục `database/` (setup hạ tầng riêng);
  - `docker-compose.infra.yml`, `deploy-infra.yml`, `scripts/*`;
  - schema cũ, notebook demo, `tests/run_ingestion.py`;
  - `DOCKER.md`, `DEPLOYMENT.md` (toàn mô tả hạ tầng cũ).
- **Dữ liệu:**
  - Mongo `knowledge_ingestion.documents`: một bản ghi mỗi file. Trạng thái `processing | draft | published | failed`; `file.sha256` unique để chống trùng.
  - File gốc giữ ở `data/files/`.
  - Qdrant: payload có thêm `category`, `tags`, `status`; index keyword cho `doc_id`, `status`, `category`, `tags`, `source_type`.
- **Code mới:**
  - `DocumentService` lo vòng đời tài liệu;
  - `IngestionService` chỉ còn pipeline (file → đoạn → vector);
  - repository Mongo/Qdrant có interface; Qdrant dùng `AsyncQdrantClient` + `query_points`.
- **API:**
  - `/v1/documents`: tải lên (202, chạy nền), danh sách, chi tiết, sửa, đăng/gỡ, xử lý lại, xóa, tải file gốc, xem đoạn;
  - `/v1/search` (mặc định chỉ `published`), `/v1/stats`, `/v1/categories`, `/health` (ping thật);
  - `/v1/ingest/` giữ cho script cũ.
- **Sửa nhỏ trong phần xử lý:**
  - audio/video chạy các bước nặng CPU qua `asyncio.to_thread`, để API không đứng trong lúc chép lời;
  - thêm `TextLoader` cho `.txt`/`.md`;
  - `TextCleaner` đổi icon gạch đầu dòng của PDF (ký tự vùng riêng `U+E000–F8FF`, gặp `U+E12C`, `U+F0B7`) thành ` - `.
- **Cấu hình:**
  - compose: service `etl`, container `knowledge_etl`, cổng 8001, mạng external `chatbot-service_chatbot_network`;
  - `.env` viết lại, trỏ `chatbot_mongo` và `chatbot_qdrant`;
  - `deploy-etl.yml` đổi sang biến mới, cần secret `ETL_INTERNAL_API_KEY`.
- **Thư viện:** ghim `qdrant-client>=1.12,<2`; nới `tiktoken` (bản 0.5.1 không cài được trên Python 3.12 Windows, code không dùng); thêm `requirements-dev.txt`, `pytest.ini`.
- **`.dockerignore`:** dòng `*.md` từng loại mất `app/prompts/punctuation_restore.md` khỏi image; đã thêm ngoại lệ.

### 4. Kiểm thử
- `tests/unit` (mới, Mongo/Qdrant/embedding giả): **30 pass**.
- Chạy thật trong Docker WSL, 17 bước đều đạt:
  - nạp FAQ và PDF, nạp trùng bị 409;
  - chưa đăng thì tra không ra; đăng xong thì tra ra đúng câu FAQ (score 0.69); gỡ thì không còn ra;
  - sửa tên đồng bộ sang Qdrant;
  - thống kê đúng; tải file gốc đúng từng byte; xóa sạch cả 3 nơi.
- **Từ container `chatbot_api`**, dùng cấu hình của AI-Service: đọc được điểm, lọc được `published`; Mongo thấy collection `documents`.
- Audio 20 giây: chép lời có dấu câu trong 6 s; `/health` vẫn trả 200 trong lúc xử lý.
- Unit AI-Service: 171 pass (không sửa).

### 5. Nạp kho tri thức
- Người dùng chọn nạp cả 4 nguồn và đăng luôn.
- **Không nạp:**
  - `realdata/AIHN.pdf`: khóa luận về tìm trẻ lạc, không liên quan, có tên và mã sinh viên;
  - 3 transcript ASR thô và biên bản họp `transcript_phan_vai_2_role.txt`;
  - file ghi âm của `realdata/`, `Câu hỏi.xlsx`, `Real_Profile.json`.

| Nhóm | Tài liệu | Đoạn | Trạng thái |
|---|---|---|---|
| `nghe` | 10 sổ tay nghề (`data/PDF`) + `kakaka1.pdf` | 202 | đăng |
| `khac` | `QUY TRÌNH HƯỚNG NGHIỆP.docx.pdf` | 134 | đăng |
| `faq` | `FAQ_30_QUESTIONS.json` | 30 | đăng |
| `tu_van_mau` | 5 bản chép `TS_*.txt` | 57 | đăng |
| `tu_van_mau` | 5 bản ghi âm `TV_*.mp3` (ASR) | 58 | **nháp**: trùng nội dung với bản chép, kết quả tra bị lặp |
| `tu_van_mau` | 2 `final transcript*.txt` (kịch bản cô Hoa) | 19 | **nháp**: có tên, lớp, trường thật của học sinh |

- **Tổng:** 25 tài liệu, 480 đoạn; 18 đăng, 7 nháp. Chi phí nạp dưới $0.05.
- **Thử tra 4 câu, kết quả đứng đầu đều đúng chủ đề:**
  - hỏi bác sĩ → sổ tay Y khoa và buổi tư vấn Bác sĩ;
  - hỏi IT → sổ tay CNTT;
  - "bố mẹ muốn học sư phạm" → câu FAQ về áp lực gia đình.
- **Sự cố khi nạp:** máy ngủ giữa chừng làm đứt kết nối của script; server vẫn xử lý tiếp nên không mất gì. Đồng hồ trong WSL bị lệch so với Windows sau khi máy ngủ.

## Phát hiện cần xử lý (đã ghi vào [open-issues](../backlog/open-issues.md))
- **`search_knowledge` của AI-Service không lọc `status`** (`app/services/knowledge/search.py`, `QdrantKnowledgeBase.search`). Hệ quả: tài liệu nháp vẫn bị agent đọc, kể cả 2 kịch bản có thông tin thật của học sinh. Cần thêm filter `status = "published"`.
- Payload mới không còn trường `source` (đường dẫn file), nên `Hit.source` phía AI-Service luôn rỗng. Dùng `title` thay thế.
- `app/database/qdrant_service.py` (AI-Service) chỉ lọc theo `source_type`, và không còn ai dùng.
- Ban đầu Claude báo nhầm là `QdrantService.search()` sẽ lỗi với `qdrant-client` 1.20 vì client đã bỏ `search`. Thực ra hàm bọc bên trong gọi `query_points`, nên vẫn chạy được.

## Trạng thái cuối session
- **ETL:** nhánh `feat/cms-api`, **chưa commit**. `.env` và `data/files/` gitignore. Bản sao `.env` cũ chỉ nằm ở scratchpad của phiên.
- Docker WSL: `knowledge_etl` chạy ở cổng 8001 (restart `unless-stopped`); kho có dữ liệu như bảng trên.
- Không sửa code AI-Service và Backend.

## Việc tiếp theo
1. **AI-Service:** thêm filter `status = published` vào `search_knowledge`. Sau đó chạy `tests/live/test_live_lookup.py` với Qdrant thật và chỉnh `knowledge.min_score`.
2. **Backend:** module proxy CMS sang ETL (`ETL_HTTP_URL`, `ETL_INTERNAL_KEY`, chỉ admin). Xem [việc BE/FE](../backlog/2026-12-16_viec-be-fe.md#p1--cms-tri-thức-proxy-sang-etl).
3. **ETL:** commit `feat/cms-api`, mở PR vào `main` khi người dùng đồng ý. Đặt secret `ETL_INTERNAL_API_KEY` trên GitHub.
4. Quyết định 2 kịch bản của cô Hoa: ẩn tên rồi đăng, hay bỏ.
5. Golden set RAG; so `text-embedding-3-small` với `large` khi cần.
