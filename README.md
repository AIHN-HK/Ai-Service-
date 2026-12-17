# AI-Service: agent đồng hành hướng nghiệp

Dịch vụ AI của dự án **AIHN / PtitCareer**. Một agent trò chuyện với học sinh THPT, đi cùng các bạn qua **5 bước hướng nghiệp**, và tự ghi những gì học sinh kể vào **hồ sơ Hành trình** (hiện trên web).

- **Stack:** Python 3.12, FastAPI, OpenAI Agents SDK 0.20, Jinja2 (prompt), MongoDB 7 (Motor), Redis 8, Docker Compose.
- **Client duy nhất là Backend** (NestJS):
  - chat qua WebSocket, một lượt mỗi kết nối;
  - trang Hành trình qua REST nội bộ.

  Frontend không gọi thẳng vào đây.

> Trạng thái (2026-12-16): chạy được đầy đủ trên Docker. Backend chưa gửi `user_id`, chưa proxy REST hành trình; Frontend chưa có trang Hành trình. Code chưa commit, chờ repo mới.

## Mục lục

- [Agent làm gì](#agent-làm-gì)
- [Kiến trúc](#kiến-trúc)
- [Chạy](#chạy)
- [Cấu hình](#cấu-hình)
- [API](#api)
- [Kiểm thử](#kiểm-thử)
- [Cấu trúc thư mục](#cấu-trúc-thư-mục)
- [Tài liệu](#tài-liệu)

## Agent làm gì

| Bước | Tên | Lấy thông tin bằng |
|---|---|---|
| 0 | Làm quen | Câu chào cố định; học sinh hỏi tự do, sẵn sàng thì sang bước 1 |
| 1 | Hiểu bản thân | Trò chuyện. Thư ký điền các ô: sở thích, khả năng, tính cách, hạn chế, học tập, ước mơ, cảm nhận về kết quả Holland… |
| 2 | Hiểu ngành nghề | Trò chuyện + Bản đồ nghề ACT; rổ 2–5 nghề, mỗi nghề một biểu mẫu 11 mục (học sinh điền trên web) |
| 3 | Hiểu trường đào tạo | Học sinh tự điền biểu mẫu trường trên web; agent đọc lại, nhận xét |
| 4 | Trải nghiệm và ra quyết định | Học sinh tự điền trải nghiệm; agent giúp chốt nghề và trường |
| 5 | Lập kế hoạch SMART | Học sinh tự viết bảng SMART; agent hỏi để từng dòng cụ thể |
| 6 | Xong | Agent tiếp tục làm người đồng hành |

Nguyên tắc chính:
- agent không chọn nghề thay học sinh;
- chỉ chuyển bước khi học sinh đồng ý;
- chuyện ngoài lề luôn có câu nối nhẹ về hành trình, trừ khi học sinh đang buồn;
- tin nhắn nguy hiểm nhận câu trả lời cố định (tổng đài 111/115).

Thiết kế chi tiết: [`claude-guide/architecture/ai-service-companion.md`](claude-guide/architecture/ai-service-companion.md).

## Kiến trúc

```
            Backend (NestJS)
   WS /ws/chat/{sessionId}        REST /api/v1/journey/{student_key}/…  (X-Internal-Key)
              │                                  │
┌─────────────▼──────────────────────────────────▼───────────────────────────┐
│ app/api        websocket.py (contract 4 frame) · journey/routes.py         │
├────────────────────────────────────────────────────────────────────────────┤
│ app/services/companion          (một lượt chat)                            │
│   ① guard     (gpt-5.4-nano)  gắn nhãn: binh_thuong | nhay_cam | nguy_hiem │
│   ② agent     (gpt-5.4-mini)  stream câu trả lời, gọi tool (kể cả tra cứu  │
│                               Qdrant / web Tavily khi cần thông tin thật)  │
│   ③ thư ký    (gpt-5.4-mini)  chạy nền sau `end`: điền ô hồ sơ, việc hẹn,  │
│                               tóm tắt; code kiểm trích dẫn rồi mới ghi     │
│ app/services/journey_service.py  sửa hồ sơ từ web                         │
├────────────────────────────────────────────────────────────────────────────┤
│ app/prompts/companion   mọi câu chữ gửi LLM (Jinja2/YAML) + ho_so.yaml     │
└────────────┬───────────────────────────────┬───────────────────────────────┘
        MongoDB                            Redis
   journeys (1 doc/học sinh)        khóa theo học sinh · rate limit        Qdrant knowledge_vectors (ETL nạp)
   chat_messages                    circuit breaker · kênh hủy            Tavily (web)
```

Chi tiết từng module: [`app/services/companion/README.md`](app/services/companion/README.md). Chi tiết prompt: [`app/prompts/README.md`](app/prompts/README.md).

## Chạy

### Docker Compose (khuyên dùng)

```bash
cp .env.example .env          # điền OPENAI_API_KEY, đổi MONGO_PASSWORD, đặt INTERNAL_API_KEY
docker compose up -d --build  # app + redis + mongodb + qdrant
curl http://localhost:8000/health
```

| Container | Cổng | Vai trò |
|---|---|---|
| `chatbot_api` | `8000` | FastAPI (Swagger: `/docs`) |
| `chatbot_mongo` | `127.0.0.1:27017` | `journeys`, `chat_messages` (DB `chatbot_service`) |
| `chatbot_redis` | `127.0.0.1:6379` | Khóa, rate limit, circuit breaker |
| `chatbot_qdrant` | `127.0.0.1:6333` | Kho tri thức (tool `search_knowledge`); ETL-Service nạp dữ liệu vào |

**Máy dev Windows:** Docker chạy trong WSL. Container chỉ sống khi còn một tiến trình `wsl`. Nếu một lượt chat bị cắt giữa chừng thì khóa học sinh còn treo 180 giây. Xem [`claude-guide/conventions/ai-service.md`](claude-guide/conventions/ai-service.md).

### Local, để phát triển

```bash
python -m venv .venv && .venv/Scripts/activate      # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Không kết nối được Mongo thì app tự dùng kho trong RAM và ghi cảnh báo vào log. Cách này chạy thử được, nhưng dữ liệu không được giữ lại. Trên Windows, khi in tiếng Việt cần đặt `PYTHONIOENCODING=utf-8`.

## Cấu hình

- **`.env`** chứa secret và địa chỉ hạ tầng. Mẫu ở [`.env.example`](.env.example).
- **`config/{APP_ENV}.yaml`** chứa tham số ứng dụng. Mặc định `APP_ENV=dev`.

| Biến môi trường | Bắt buộc | Mô tả |
|---|:---:|---|
| `OPENAI_API_KEY` | ✅ | Key OpenAI |
| `MONGODB_URI`, `MONGO_USER`, `MONGO_PASSWORD` | ✅ | MongoDB |
| `REDIS_URL` | | Mặc định `redis://localhost:6379` |
| `KNOWLEDGE_QDRANT_URL`, `KNOWLEDGE_QDRANT_API_KEY` | | Kho tri thức cho tool `search_knowledge` (collection `knowledge_vectors` do ETL-Service nạp). Thiếu thì tool báo agent "chưa dùng được" |
| `TAVILY_API_KEY` | | Tìm web cho tool `search_web`. Thiếu thì tool báo agent "chưa dùng được" |
| `INTERNAL_API_KEY` | ngoài dev | Khóa cho REST hành trình (header `X-Internal-Key`). Để trống thì chỉ dev được gọi |
| `COMPANION_AGENT_MODEL`, `COMPANION_RECORDER_MODEL`, `COMPANION_GUARD_MODEL` | | Ghi đè model trong yaml |
| `APP_ENV` | | Tên file trong `config/`, mặc định `dev` |

Mục `companion:` trong `config/dev.yaml`:

| Khóa | Giá trị | Ý nghĩa |
|---|---|---|
| `agent_model` / `recorder_model` / `guard_model` | `gpt-5.4-mini` / `gpt-5.4-mini` / `gpt-5.4-nano` | Model cho 3 vai trò |
| `agent_reasoning_effort`, `agent_temperature` | `none`, `0.8` | Model reasoning chỉ nhận `temperature` khi effort = `none` |
| `reasoning_effort` | `low` | Cho thư ký và guard |
| `session_gap_hours` | `3` | Nghỉ từ chừng này trở lên thì mở buổi mới (qua ngày giờ VN cũng mở buổi mới) |
| `compress_after_turns`, `keep_last_turns` | `30`, `10` | Nén phần đầu của buổi dài |
| `basket_max` | `5` | Số nghề tối đa trong rổ |
| `heartbeat_seconds` | `10` | Gửi token rỗng giữ kết nối khi agent đang gọi tool |
| `lock_wait_seconds`, `lock_ttl_seconds` | `20`, `180` | Khóa theo học sinh |
| `guard_enabled`, `guard_timeout_seconds` | `true`, `4` | Guard chậm hơn mức này thì lượt được coi là bình thường |
| `lookup_max_per_turn`, `lookup_timeout_seconds` | `3`, `12` | Số lần tra (kho tri thức + web) tối đa mỗi lượt; thời gian chờ mỗi lần tra |
| `kb_results`, `web_results`, `lookup_chars` | `4`, `5`, `700` | Số kết quả đưa cho agent; độ dài tối đa mỗi đoạn |

Mục `knowledge:` có `qdrant_collection` (`knowledge_vectors`), `embedding_model` (`text-embedding-3-small`, phải trùng với model của ETL) và `min_score` (`0.3`). Kho do ETL-Service quản lý qua trang CMS. Mỗi điểm có `status`, và agent chỉ nên dùng `published`; `search_knowledge` **chưa lọc** trường này, xem `claude-guide/backlog/open-issues.md`. Payload: `content`, `title`, `status`, `category`, `tags`, `source_type`, `doc_id` (không còn `source`). Mục `search:` có `depth` (Tavily `basic` hoặc `advanced`) và `timeout`.

Hồ sơ gồm những ô nào, nhãn gì, cần bao nhiêu mục thì "vững": tất cả nằm trong [`app/prompts/companion/ho_so.yaml`](app/prompts/companion/ho_so.yaml), không cần sửa code.

## API

### WebSocket: contract với Backend (không được phá)

`ws://host:8000/ws/chat/{sessionId}`: Backend mở một kết nối mới cho mỗi lượt.

Backend gửi một frame:
```json
{ "sessionId": 12, "message": "…", "profile_json": {…}, "test_json": {…}, "history": [], "user_id": 34 }
```
- `user_id` là trường tùy chọn, Backend chưa gửi. Khi có thì `student_key = "user-{user_id}"`, khi chưa có thì `"session-{sessionId}"`.
- AI-Service bỏ qua `history`: lịch sử do AI-Service tự giữ.

AI-Service chỉ trả 4 loại frame:

| `type` | Nội dung |
|---|---|
| `start` | Bắt đầu lượt |
| `token` | `content`: một đoạn chữ. Chuỗi rỗng là tín hiệu giữ kết nối, gửi mỗi 10 s |
| `end` | Kết thúc. Chỉ gửi khi đã có ít nhất một token có chữ |
| `error` | `content`: thông báo lỗi |

Backend cắt kết nối khi 30 s không có frame nào, hoặc khi cả lượt quá 120 s. Đóng socket nghĩa là hủy lượt; lượt dở không được lưu.

### REST: trang Hành trình (Backend → AI-Service)

Gốc: `/api/v1/journey/{student_key}`, header `X-Internal-Key`. Mọi lệnh sửa gửi kèm `revision` lấy từ lần đọc gần nhất (DELETE gửi trong query `?revision=`). Sửa thành công thì trả lại toàn bộ hành trình với `revision` mới.

| Method | Đường dẫn | Body | Ghi chú |
|---|---|---|---|
| GET | `` | — | Hành trình + `steps`, `ho_so_labels`, `welcome` (khi chưa có buổi nào). Không trả `log`, `safety_events` |
| GET | `/sessions` | — | Danh sách buổi |
| GET | `/messages?limit=&before=&session_no=` | — | Tin nhắn, tối đa 200 |
| POST | `/slots/{slot}` | `{revision, text}` | Học sinh thêm một mục vào ô bước 1 |
| PATCH | `/slots/{slot}/{id}` | `{revision, text}` | Sửa; mục được đánh dấu `edited`, thư ký không ghi đè |
| DELETE | `/slots/{slot}/{id}?revision=` | — | |
| POST | `/basket` | `{revision, name}` | 422 nếu rổ đầy hoặc trùng |
| DELETE | `/basket/{name}?revision=` | — | |
| PUT | `/basket/{name}/form` | `{revision, bieu_mau: {11 khóa}}` | Biểu mẫu nghề |
| PUT | `/basket/{name}/reason` | `{revision, ly_do_chon}` | |
| PUT | `/forms/schools` | `{revision, form}` | Bước 3 |
| PUT | `/forms/experience` | `{revision, form}` | Bước 4 |
| PUT | `/decision` | `{revision, nghe, truong, ly_do}` | Bước 4. Gửi chuỗi rỗng để xóa |
| PUT | `/forms/plan` | `{revision, form}` | Bước 5, bảng SMART |
| PATCH | `/appointments/{id}` | `{revision, done}` | |
| DELETE | `` | — | Xóa hành trình và toàn bộ tin nhắn (khi xóa tài khoản) |

Mỗi lần lưu biểu mẫu trên web được ghi vào `cap_nhat_web`. Ở lượt chat sau, agent nhắc tới phần vừa lưu.

| Mã lỗi | Khi nào |
|---|---|
| 401 / 503 | Sai `X-Internal-Key`, hoặc đang ngoài dev mà chưa đặt `INTERNAL_API_KEY` |
| 404 | Không tìm thấy mục |
| 409 | `revision` cũ: tải lại rồi sửa lại |
| 422 | Dữ liệu sai hoặc sửa bị cấm (ô không có trong phiếu, rổ đầy…) |
| 423 | Đang có lượt chat giữ khóa học sinh: thử lại sau vài giây |

Schema đầy đủ: [`app/schemas/journey.py`](app/schemas/journey.py), hoặc Swagger `/docs`. Dữ liệu mẫu cho Frontend: `../FE-MOCK-JOURNEY.json`.

Ngoài ra còn `GET /health`, `GET /api/v1/logs?lines=50` (debug) và `POST /api/v1/chat/cancel` (hủy lượt qua Redis Pub/Sub).

## Kiểm thử

```bash
python -m pytest tests/unit -q                                       # 171 test, không gọi mạng
RUN_LIVE=1 python -m pytest tests/live/test_live_turn.py -q -s       # gọi OpenAI thật, chạy từng file
RUN_LIVE=1 python -m pytest tests/live/test_live_e2e_happy.py -q -s  # kịch bản trọn hành trình, ghi báo cáo
```

Chi tiết: [`tests/README.md`](tests/README.md).

## Cấu trúc thư mục

```
chatbot-service/
├── app/
│   ├── main.py                 FastAPI + lifespan (Mongo, index, listener hủy)
│   ├── api/                    deps.py (ráp service) · v1/chat (WS, hủy, logs) · v1/journey (REST)
│   ├── core/config.py          đọc .env + config/{env}.yaml
│   ├── services/
│   │   ├── companion/          guard, agent, thư ký, bản tin, tool, buổi, tiến độ   → README riêng
│   │   ├── journey_service.py  sửa hồ sơ từ web
│   │   ├── knowledge/          Holland · Bản đồ nghề ACT · search.py (Qdrant, Tavily)
│   │   └── llm/agents_runtime.py  bọc Agents SDK (stream, structured output, ModelSettings)
│   ├── schemas/                journey.py (hồ sơ) · chat.py (frame WS)
│   ├── database/               journey_repository · message_repository (Mongo, có bản RAM) · redis_client
│   ├── middleware/             logging · rate limit · circuit breaker · semaphore LLM
│   ├── prompts/                prompt Jinja2/YAML + ho_so.yaml                     → README riêng
│   └── utils/                  prompt_loader · student_lock · text (kiểm trích dẫn) · background_tasks
├── config/dev.yaml
├── data/knowledge/act_map.json Bản đồ nghề ACT (sinh bởi scripts/build_act_map.py)
├── tests/                      unit · live (+ reports/) · performance (cũ)               → README riêng
├── claude-guide/               sổ tay dự án (tiếng Việt): kiến trúc, quyết định, nhật ký session
├── archive/                    code cũ (v1, LangGraph, prototype). Chỉ trên máy, không vào git
├── docs/                       tài liệu của bản LangGraph cũ, CHƯA cập nhật (xem ghi chú dưới)
├── Dockerfile · docker-compose.yml · entrypoint.sh · requirements.txt
```

Code trong `archive/` không được import từ `app/`.

## Tài liệu

| Tài liệu | Nội dung |
|---|---|
| [`claude-guide/README.md`](claude-guide/README.md) | Trạng thái, mục lục sổ tay |
| [`claude-guide/architecture/ai-service-companion.md`](claude-guide/architecture/ai-service-companion.md) | Kiến trúc agent đồng hành |
| [`claude-guide/architecture/system-overview.md`](claude-guide/architecture/system-overview.md) | 3 service và contract Backend ↔ AI-Service |
| [`claude-guide/backlog/open-issues.md`](claude-guide/backlog/open-issues.md) | Việc còn mở |
| `../THIET-KE-AGENT.md`, `../FE-HANDOFF.md` | Bản thiết kế agent; mô tả trang và API cho Frontend |

`docs/API_GUIDE.md`, `docs/CLIENT_INTEGRATION.md`, `docs/TESTING.md` và `docs/WS_CANCEL_MIDDLEWARE.md` mô tả bản LangGraph cũ (có frame `queued`, `cancelled`, `tool_start`, endpoint `/chat`, `/history`), **không còn đúng**. Khi cần tra API, hãy dùng README này hoặc Swagger.
