# ETL-Service: kho tri thức và API cho CMS

Cập nhật: 2026-12-17 ([session 007](../sessions/007_2026-12-17_etl-cms-kho-tri-thuc.md)). Trang này là bản tổng quan. Chi tiết API, cấu trúc code và cách chạy nằm ở `knowledge-ingestion-service/README.md`.

Quyết định liên quan:
- [0019](../decisions/0019-backend-la-cong-vao.md): Backend là cổng vào;
- [0020](../decisions/0020-etl-dung-chung-ha-tang-ai-service-cho-cms.md): dùng chung hạ tầng, trạng thái tài liệu;
- [0018](../decisions/0018-tool-tra-cuu-kho-tri-thuc-va-web.md): phía AI-Service đọc kho.

## Vị trí trong hệ thống

```
CMS (Frontend admin) ─► Backend (JWT, vai trò admin) ─X-Internal-Key─► ETL :8001  (container knowledge_etl)
                                                                         │ file gốc   → data/files/
                                                                         │ tài liệu   → Mongo chatbot_mongo / knowledge_ingestion.documents
                                                                         │ đoạn+vector→ Qdrant chatbot_qdrant / knowledge_vectors
AI-Service: tool search_knowledge ── đọc Qdrant (phải lọc status = published) ◄──┘
```

Backend chưa có module proxy, nên hiện chỉ gọi thẳng ETL được (lúc phát triển).

## Vòng đời tài liệu

```
POST /v1/documents → processing ─(chạy nền: load → clean → chunk → dedup → embed)─► draft | failed
draft ─publish─► published ─unpublish─► draft
draft | failed | published ─reprocess─► processing ─► draft
DELETE (khi không processing): xóa Mongo + điểm Qdrant + file gốc
```

- Chống trùng bằng `sha256` của file: trả 409 kèm `existing_id`.
- Service khởi động lại thì tài liệu còn `processing` chuyển thành `failed`.
- 6 nhóm cố định: `nghe`, `nganh_truong`, `ky_nang`, `faq`, `tu_van_mau`, `khac`.
- Loại file:
  - `.pdf`, `.docx`, `.txt`, `.md`;
  - `.mp3`, `.wav`, `.m4a` (ASR Sherpa-ONNX, thêm dấu câu bằng `gpt-4o-mini`), `.mp4`;
  - `.json` (FAQ: mỗi câu hỏi một đoạn).
- Embedding `text-embedding-3-small`, chia đoạn 1000/200 ký tự.

## Payload mỗi điểm Qdrant (contract với AI-Service)

| Trường | Ghi chú |
|---|---|
| `content` | Nội dung đoạn |
| `title` | Tên tài liệu; sửa trên CMS thì đổi theo |
| `status` | `draft` / `published` / `processing`. **AI-Service chỉ được dùng `published`** |
| `category`, `tags`, `source_type` | Lọc được (có index keyword) |
| `doc_id`, `chunk_id`, `chunk_index`, `created_at` | |

Không còn trường `source` như bản cũ.

## API (prefix `/v1`, header `X-Internal-Key`)

| Nhóm | Endpoint |
|---|---|
| Tài liệu | `POST/GET /documents`, `GET/PATCH/DELETE /documents/{id}`, `POST /documents/{id}/publish\|unpublish\|reprocess`, `GET /documents/{id}/file`, `GET /documents/{id}/chunks` |
| Tiện ích | `POST /search` (thử tra như agent), `GET /stats`, `GET /categories`, `GET /health` (không cần key) |
| Cũ | `POST /ingest/` (script, xử lý đồng bộ) |

Mã lỗi: 404, 409 (trùng file / sai trạng thái), 413, 415, 422. Bảng đầy đủ ở README của repo ETL.

## Kho hiện có (2026-12-17)

25 tài liệu, 480 đoạn. 18 đã đăng:
- 10 sổ tay nghề, bản đồ nghề ILO (`kakaka1`), quy trình tự hướng nghiệp;
- FAQ 30 câu;
- 5 buổi tư vấn mẫu (bản chép).

7 để nháp: 5 bản ghi âm trùng nội dung, 2 kịch bản của cô Hoa có thông tin thật của học sinh. Danh sách theo từng file: [session 007](../sessions/007_2026-12-17_etl-cms-kho-tri-thuc.md#5-nạp-kho-tri-thức).
