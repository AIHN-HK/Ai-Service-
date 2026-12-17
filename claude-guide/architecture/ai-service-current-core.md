# Kiến trúc hiện tại — Core service

> **Đã cũ (2026-12-16).** Graph LangGraph tối giản đã chuyển vào `archive/v1_core/`. Kiến trúc đang chạy: [ai-service-companion.md](ai-service-companion.md). Phần hạ tầng và middleware dưới đây vẫn đúng phần lớn.

Cập nhật: 2026-12-08 (theo nhánh `p1`, sau đợt archive). Mọi đường dẫn tính từ `chatbot-service/`. Bức tranh 3 service: [system-overview.md](system-overview.md).

## Hạ tầng (docker-compose)

| Container | Image | Cổng | Vai trò |
|---|---|---|---|
| `chatbot_api` | build từ `Dockerfile` | `8000` (public) | FastAPI + LangGraph, 1 tiến trình uvicorn |
| `chatbot_redis` | `redis:8` | `127.0.0.1:6379` | LangGraph checkpoint (DB 0), rate limit, circuit breaker, pub/sub hủy request |
| `chatbot_mongo` | `mongo:7.0` | `127.0.0.1:27017` | Kết quả test (resolve `test_id`), collection `chat_history` (hiện không có gì ghi vào) |
| `chatbot_qdrant` | `qdrant/qdrant:latest` | `127.0.0.1:6333` | Chưa dùng |

- `Dockerfile` build 2 tầng (builder rồi runtime) và chạy bằng `appuser` thông qua `entrypoint.sh` (`gosu`).
- Image chỉ chép `app/`, `data/`, `config/`. `archive/` không nằm trong image.
- `./data` và `./logs` được mount vào container.

## Luồng một tin nhắn

```
Client ──WS /ws/chat/{thread_id}──► websocket.py
   │  rate limit (user_id hoặc thread_id) → send "start"
   │  llm_semaphore (≤ queue.max_concurrent) → circuit breaker "openai"
   ▼
ChatService.chat_stream(message, thread_id, user_id)
   │  input  = {messages: [HumanMessage], user_id}
   │  config = {configurable: {thread_id, user_id}}
   ▼
graph.astream_events(v2)
   START → agent (get_llm().ainvoke([System] + 40 tin gần nhất)) → END
   │  checkpointer Redis lưu messages theo thread_id
   ▼
event: token… → end {usage, cost}   (hoặc error)
```

- Tin nhắn mới đến khi lượt trước chưa xong được **xếp hàng** (`queued`). `{"type":"cancel"}` hủy lượt đang chạy qua Redis Pub/Sub.
- REST `POST /api/v1/chat` đi cùng đường nhưng dùng `graph.ainvoke` (không stream).

## Thành phần trong `app/`

| Module | Ghi chú |
|---|---|
| `main.py` | Lifespan: kết nối Mongo, tạo `AsyncRedisSaver` (fallback `MemorySaver`), `init_global_graph`, listener hủy request |
| `api/v1/chat/routes.py` | `/chat`, `/chat/cancel`, `/history/{id}`, `/stats`, `/logs` |
| `api/v1/chat/websocket.py` | Stream, queue, cancel |
| `core/config.py` | `.env` (secret) + `config/{APP_ENV}.yaml` (tham số) |
| `core/graph.py` | Graph tối giản, xem [ADR 0004](../decisions/0004-graph-toi-gian-giu-api-contract.md) |
| `services/chat_service.py` | Cầu nối API ↔ graph, tính token/chi phí (giá gpt-4o-mini) |
| `services/llm/llm_client.py` | Singleton `ChatOpenAI` (`gpt-4o-mini`, temperature 0.2, 3 lần retry) |
| `database/` | `async_mongodb_service`, `redis_client`, `qdrant_service` |
| `middleware/` | Logging, rate limit, circuit breaker, request queue |
| `schemas/` | `chat.py`, `common.py`, `state.py` (`ChatState`: messages + user_id) |
| `utils/` | `tokens.py` (tiktoken), `background_tasks.py` |

## Chưa có (sẽ xây lại)

Hồ sơ người dùng, luồng tư vấn nhiều giai đoạn, tool, RAG, web research, trí nhớ dài hạn, lưu lịch sử vào Mongo. Hướng đề xuất: [backlog/rebuild-roadmap.md](../backlog/rebuild-roadmap.md).
