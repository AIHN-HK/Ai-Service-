# 0004 — Graph tối giản, giữ nguyên contract API

- **Ngày:** 2026-11-26
- **Trạng thái:** Đã thực hiện trên `p1`, chưa commit

## Bối cảnh
Sau khi archive logic v1, `chat_service` và `main.py` vẫn import graph. Nếu để trống, service không khởi động được và các test API/WebSocket không chạy được.

## Quyết định
- `app/core/graph.py`: một node `agent` duy nhất, `START → agent → END`. Node này gọi LLM với system prompt ngắn và tối đa 40 tin nhắn gần nhất. Hai hằng số `AGENT_NODE` và `MAX_CONTEXT_MESSAGES` được đặt ở đầu file.
- `app/schemas/state.py`: `ChatState(MessagesState)` chỉ thêm `user_id`.
- `chat_service.py`:
  - Giữ nguyên chữ ký `chat_async(...)`, `chat_stream(...)`, `get_history(...)`.
  - Vẫn **nhận** `profile_data`, `holland_data`, `context`, `history` nhưng **chưa dùng**.
  - Bỏ `_inject_user_memory` (logic profile client đè DB) và `_load_current_thread_history` (điều kiện luôn đúng, có nguy cơ nhân đôi lịch sử).
  - Stream event chỉ lấy từ các node trong `STREAMED_NODES`.
  - Sửa lỗi cũ: `ChatService.__init__` trước đây import `graph` theo giá trị lúc import (có thể là `None`). Giờ code đọc qua module.
- REST/WebSocket: `profile_json`/`test_json` đổi từ model Pydantic v1 sang `dict`.

## Lý do
- Service luôn chạy được, làm nền để xây lại từng phần.
- Client (web/app) không phải sửa trong lúc backend được làm lại.

## Hệ quả
- Lịch sử hội thoại chỉ nằm trong checkpoint Redis (theo `thread_id`).
- Khi xây lại, chỉ cần thêm node/tool vào graph và bổ sung `STREAMED_NODES`.
