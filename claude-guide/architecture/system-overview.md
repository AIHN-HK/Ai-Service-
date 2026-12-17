# Tổng quan hệ thống — 3 service

Cập nhật: 2026-12-17 (thêm ETL/CMS, session 007). Viết theo code đọc được trên đĩa, không theo tài liệu cũ.

## Các service

| Thư mục | Repo | Nhánh hiện tại | Stack | Vai trò |
|---|---|---|---|---|
| `Backend/` | `github.com/AIHN-HK/Backend` | `main` | NestJS (Node 24, pnpm), PostgreSQL 16 + Prisma, Redis 7 + Bull, Socket.IO | API chính cho Frontend: tài khoản, bài Holland, danh mục nghề O\*NET, gợi ý nghề, lộ trình, lưu tin nhắn chat. Là **client duy nhất** của AI-Service |
| `chatbot-service/` | `github.com/AIHN-HK/AI-Service` | `p1` | Python 3.12, FastAPI, OpenAI Agents SDK, Redis, MongoDB, Qdrant (chưa dùng) | Agent đồng hành: stream token qua WebSocket, giữ hành trình và lịch sử chat của học sinh, REST cho trang Hành trình ([kiến trúc](ai-service-companion.md)) |
| `knowledge-ingestion-service/` | `github.com/AIHN-HK/ETL-Service` | `feat/cms-api` (chưa merge) | Python 3.11, FastAPI, OpenAI embedding, Sherpa-ONNX | ETL + API cho **trang CMS** quản lý tri thức: tài liệu (PDF/DOCX/TXT/audio/video/FAQ) → đoạn → vector, ghi vào Mongo/Qdrant **của AI-Service**; đăng/gỡ theo trạng thái ([kiến trúc](etl-service.md)) |

Frontend (`Frontend/`, React + Vite, cổng 5173) được clone vào workspace từ 2026-12-15 để đọc; chỉ nói chuyện với Backend.

## Luồng dữ liệu

```
Frontend ──HTTP/Socket.IO──► Backend (NestJS :3000)   ◄── cổng vào duy nhất (ADR 0019)
                                │  lưu session/tin nhắn vào PostgreSQL (sẽ bỏ phần tin nhắn, ADR 0012)
                                │  AiService.streamAsk()        (dự kiến) proxy Hành trình      (dự kiến) proxy CMS, chỉ admin
                                ▼  WebSocket {AI_WS_URL}/ws/chat/{sessionId}  │ REST /api/v1/journey      │ REST /v1/documents… (X-Internal-Key)
                          AI-Service (FastAPI :8000) ◄─────────────────────────┘                          ▼
                                │  Agents SDK; Mongo `journeys`, `chat_messages`; Redis       ETL-Service (FastAPI :8001)
                                │  tool search_knowledge: đọc Qdrant                            │ ghi tài liệu + vector
                                ▼                                                               ▼
                          chatbot_mongo (db knowledge_ingestion) + chatbot_qdrant (knowledge_vectors)  ◄── dùng chung (ADR 0020)
```

## Contract Backend ↔ AI-Service

Đây là ranh giới quan trọng nhất khi sửa AI-Service. Nguồn: `Backend/src/modules/chat/ai.service.ts`, `chat.contracts.ts`; `chatbot-service/app/api/v1/chat/websocket.py`.

**Kết nối:** Backend mở **một WebSocket mới cho mỗi lượt** tới `{AI_WS_URL}/ws/chat/{sessionId}`. `sessionId` là số nguyên (id phiên chat trong PostgreSQL), nên `thread_id` phía AI = id phiên của Backend.

**Backend gửi** (một frame JSON sau khi `open`):

Từ [session 008](../sessions/008_2026-12-17_backend-noi-ai-service.md) (nhánh Backend `feat/hanh-trinh-ai-service`, chưa merge):

```json
{ "sessionId": 123, "user_id": 42, "message": "...", "profile_json": {}, "test_json": {...} }
```

- `user_id`: AI-Service dùng làm khóa học sinh `user-{user_id}`. Mỗi học sinh có **một** `ChatSession` nên `sessionId` cố định ([ADR 0022](../decisions/0022-mot-khung-chat-moi-hoc-sinh.md)).
- Không còn `history` (lịch sử chỉ ở Mongo `chat_messages`) và `career_context`.
- `test_json` = `{ranked:[{type,score,rank}], scores, top3, top_code, max_score: 100}`, điểm **phần trăm 0–100** ([ADR 0021](../decisions/0021-trac-nghiem-5-moc-mot-bai.md), [backend-holland](backend-holland.md)).
- AI-Service đọc đúng **một** frame mỗi kết nối, chờ tối đa 15 s; `sessionId` trong frame phải khớp path.

**Backend chấp nhận** đúng 4 loại frame `type`: `start`, `token` (`content` là string), `end`, `error`. Loại khác → `AI_PROTOCOL_ERROR` và lượt bị hủy.

| Giới hạn phía Backend | Mặc định |
|---|---|
| Kết nối (`AI_CONNECT_TIMEOUT_MS`) | 10 s |
| Im lặng giữa 2 frame (`AI_IDLE_TIMEOUT_MS`) | 30 s |
| Tổng thời gian một lượt (`AI_MAX_DURATION_MS`) | 120 s |
| Tổng độ dài token | 256 000 ký tự |
| `end` mà chưa có token nào | Lỗi `AI_PROTOCOL_ERROR` |

**Hủy:** Backend dừng bằng cách **đóng socket**, không gửi `{"type":"cancel"}`. AI-Service hủy lượt và không lưu gì của lượt dở.

**AI-Service gửi** (từ 2026-12-15) đúng 4 loại frame:
- `start`.
- `token`: chuỗi `content`. Khi agent đang gọi tool, cứ 10 s gửi một `token` rỗng `""` để giữ kết nối. Backend **cố ý chuyển cả token rỗng** lên Frontend: Frontend dùng nó để đặt lại bộ đếm 35 s, chỉ không vẽ ra ([ADR 0022](../decisions/0022-mot-khung-chat-moi-hoc-sinh.md)).
- `end`: chỉ gửi khi đã có token có nội dung.
- `error` (`content` là thông báo).

Bộ ghi chép chạy nền sau `end`, không ảnh hưởng thời gian của lượt.

## Contract Backend → ETL-Service (CMS)

Backend chưa làm phần này. Chi tiết: [etl-service.md](etl-service.md), README của repo ETL, [ADR 0019](../decisions/0019-backend-la-cong-vao.md).

- Base `{ETL_HTTP_URL}/v1`, header `X-Internal-Key`. Ngoài dev, thiếu key thì trả 401, ETL chưa đặt key thì 503. `GET /health` không cần key.
- Backend kiểm JWT và vai trò admin, rồi chuyển tiếp nguyên body và mã lỗi: 404, 409 (trùng file / sai trạng thái), 413, 415, 422.
- `POST /documents` là multipart (`file`, `category`, `title?`, `tags?`, `description?`) và trả 202. Trang CMS theo dõi `status` qua `GET /documents/{id}`.

## Contract ETL → AI-Service (kho tri thức)

ETL ghi, AI-Service đọc collection Qdrant `knowledge_vectors`.
- Embedding: `text-embedding-3-small`, 1536 chiều. Hai phía phải trùng model.
- Payload: `content`, `title`, `status`, `category`, `tags`, `source_type`, `doc_id`, `chunk_index`.
- **Bên đọc chỉ được dùng `status = "published"`.** `search_knowledge` hiện chưa lọc trường này, xem open-issues.

## REST Hành trình (AI-Service → Backend proxy)

Prefix `{AI_HTTP_URL}/api/v1/journey/{student_key}`, header `X-Internal-Key`. Backend (module `journey/`, session 008) mở lại cùng các route dưới `/api/v1/journey`, `student_key = user-{userId}` từ JWT; giữ mã 404/409/422/423, lỗi khác thành 503; gọi `DELETE /{student_key}` trước khi xóa Postgres khi "Làm lại từ đầu" hoặc xóa tài khoản. Chi tiết: `Backend/doc/hanh-trinh-ai-service.md`. Mọi lệnh sửa gửi kèm `revision` lấy từ lần đọc gần nhất (DELETE: query `?revision=`). Lỗi: 409 revision cũ, 404, 422 dữ liệu sai hoặc sửa bị cấm, 423 đang có lượt chat (thử lại). Chi tiết: [ADR 0012](../decisions/0012-hanh-trinh-luu-o-ai-service.md), bảng endpoint ở [việc BE/FE](../backlog/2026-12-16_viec-be-fe.md#api-hành-trình-của-ai-service).

## Hạ tầng dữ liệu

| Dữ liệu | Nơi lưu | Ai ghi | Ai đọc |
|---|---|---|---|
| Tài khoản, Holland, danh mục nghề, phiên chat | PostgreSQL (Backend) | Backend | Backend |
| Gợi ý nghề, lộ trình, tin nhắn (`ChatMessage`) | PostgreSQL (Backend) | Backend | Backend. **Sẽ bỏ** (ADR 0011, 0012) |
| Hành trình học sinh (1 doc/học sinh) | MongoDB `journeys` (`chatbot_mongo`) | AI-Service (agent, recorder, REST) | AI-Service; Backend qua REST |
| Tin nhắn chat | MongoDB `chat_messages` | AI-Service | AI-Service; Backend qua REST |
| Khóa học sinh, rate limit, circuit breaker, kênh hủy | Redis (`chatbot_redis`) | AI-Service | AI-Service |
| Vector tri thức (đoạn + `status`) | Qdrant `chatbot_qdrant` / `knowledge_vectors` | ETL-Service | AI-Service, tool `search_knowledge` |
| Tài liệu tri thức (`documents`: trạng thái, nhóm, file) | MongoDB `chatbot_mongo` / `knowledge_ingestion` | ETL-Service | ETL (CMS); AI-Service chưa đọc |
| File gốc tài liệu | `knowledge-ingestion-service/data/files/` | ETL-Service | ETL (tải về, xử lý lại) |

Mỗi service có `docker-compose.yml` riêng, chưa có compose chung cho cả workspace. Compose của ETL không có CSDL riêng: nó nối vào mạng `chatbot-service_chatbot_network`, nên phải chạy compose của AI-Service trước. Elasticsearch đã bỏ (2026-12-17).

## Chi tiết từng service

- AI-Service: [ai-service-companion.md](ai-service-companion.md); bản cũ [ai-service-current-core.md](ai-service-current-core.md), [ai-service-v1-legacy.md](ai-service-v1-legacy.md).
- Backend: [backend-holland.md](backend-holland.md) (chấm Holland, `test_json`, gợi ý nghề), `Backend/README.md`, `Backend/src/modules/chat/` (cầu nối AI). README Backend có link tới `docs/career-platform-v2-architecture.md` nhưng thư mục `docs/` không có trong repo.
- ETL-Service: [etl-service.md](etl-service.md), `knowledge-ingestion-service/README.md`.
