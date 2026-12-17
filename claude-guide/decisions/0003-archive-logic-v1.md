# 0003 — Chuyển toàn bộ logic v1 vào archive để làm lại

- **Ngày:** 2026-11-26
- **Trạng thái:** Đã thực hiện trên `p1`, chưa commit

## Bối cảnh
Review ([2026-11-26](../reviews/2026-11-26_v1-graph-tools-review.md)) cho thấy lỗi của v1 nằm ở thiết kế: trạng thái có 3 nguồn sự thật, tool ghi JSON tự do, cache tool quá rộng, tool chạy song song không an toàn. Vá từng chỗ không giải quyết được gốc rễ. Người dùng muốn "làm lại cho chuẩn chỉ".

## Quyết định
Chuyển sang `archive/v1/` (giữ nguyên đường dẫn bên trong) mọi thứ **không phải core service**:

| Chuyển vào archive | Giữ trong `app/` (core) |
|---|---|
| `core/graph.py` (5 State), `core/agents/` | `main.py`, `api/v1/chat/` (REST + WS) |
| `core/features/` (toàn bộ tool) | `core/config.py` |
| `prompts/` | `services/chat_service.py`, `services/llm/` |
| `core/cache.py` (semantic/tool/search/embedding cache) | `database/` (Mongo, Redis, Qdrant client) |
| `database/langmem_store.py` | `middleware/` (logging, rate limit, circuit breaker, queue) |
| `schemas/user.py`, `memory.py`, `search.py`, `state.py` cũ | `schemas/chat.py`, `common.py`, `state.py` mới |
| `utils/profile.py`, `safe_tool_node.py`, `embedding.py` | `utils/tokens.py`, `background_tasks.py` |
| `services/session_manager.py` (đã không dùng) | |
| docs, notebooks, data mẫu, test của các phần trên | |

## Lý do
- Ranh giới rõ: `app/` chỉ còn hạ tầng ổn định, logic mới sẽ được xây vào trên nền đó.
- Không xóa gì: code cũ vẫn đọc được để tái sử dụng có chọn lọc (prompt, form thẩm định, guard…).
- Dùng `git mv` để git ghi nhận đây là đổi chỗ (rename), không phải xóa rồi tạo lại.

## Hệ quả
- Qdrant client vẫn ở core nhưng chưa có gì dùng tới.
- Không còn chỗ nào ghi collection `chat_history` trong Mongo, nên `/api/v1/history` trả 404 với thread mới.
- `config/dev.yaml` và `config.py` vẫn chứa các khóa của v1. `requirements.txt` vẫn có `langmem`.
- `docs/API_GUIDE.md` và `docs/CLIENT_INTEGRATION.md` vẫn mô tả `profile_json` theo kiểu v1.
