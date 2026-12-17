# Hướng xây lại đề xuất

> **Trạng thái: đề xuất, một phần đã thay thế.** Mục 1, 2, 4, 6, 7 đã được thay bằng hướng agent đồng hành ([ADR 0007](../decisions/0007-agent-dong-hanh-thay-state-machine.md), [0008](../decisions/0008-openai-agents-sdk.md), [0010](../decisions/0010-buoi-va-ho-so-theo-hoc-sinh.md)): không còn State/bước do code chuyển, tool nhỏ có kiểu và gate trong tool, bản tin hành trình thay prompt từng bước, bộ nhớ 3 tầng. Mục 3, 5, 8 vẫn còn giá trị. Lộ trình mới: [ai-service-agent-dong-hanh.md](../architecture/ai-service-agent-dong-hanh.md#còn-thiếu-so-với-app).

Mỗi đề xuất dưới đây xuất phát từ một lỗi của v1 ([review](../reviews/2026-11-26_v1-graph-tools-review.md)).

## 0. Ràng buộc từ Backend (thêm 2026-12-08)
AI-Service mới phải chạy được với Backend hiện tại: WS `/ws/chat/{sessionId}`, chỉ gửi frame `start`/`token`/`end`/`error`, xong lượt trong giới hạn thời gian của Backend. Xem [system-overview](../architecture/system-overview.md#contract-backend--ai-service) và mục **Tích hợp** trong [open-issues](open-issues.md#tích-hợp-giữa-các-service).

## 1. Một nguồn sự thật cho trạng thái
- **v1:** state của graph, MongoDB và `profile_json` client gửi lệch nhau.
- **Đề xuất:** coi state của graph (qua checkpointer) là nguồn chính trong phiên. Tool trả về `Command(update={...})` để graph và router thấy thay đổi ngay. MongoDB chỉ là nơi lưu bền, ghi sau mỗi lượt. Client không gửi profile để đè dữ liệu.

## 2. Tool có kiểu rõ ràng, không ghi JSON tự do
- **v1:** `update_user_profile(updates: str)` gộp mọi khóa, LLM tự đặt được cờ của guard.
- **Đề xuất:** mỗi bước có tool nhỏ với tham số Pydantic, ví dụ `add_hobby`, `remove_target_career`, `record_holland_accuracy(score)`, `save_career_form(form)`. Các cờ như `is_confirmed` hay `career_verified` do Python tự tính, LLM không ghi được. Thêm/sửa/xóa phần tử list theo khóa (tên ngành, tên trường).

## 3. `user_id` lấy từ server
- **Đề xuất:** dùng `InjectedState` / `InjectedToolArg` hoặc đọc từ `config["configurable"]`, bỏ `user_id` khỏi schema tool mà LLM nhìn thấy.

## 4. Chuyển bước do code quyết định
- **Đề xuất:** khai báo các bước như dữ liệu, gồm danh sách slot bắt buộc và hàm kiểm tra. `advance_state` chỉ kiểm tra theo khai báo đó; slot được khởi tạo khi vào bước. Có thể dùng `interrupt()` của LangGraph để chờ người dùng xác nhận chuyển bước.

## 5. An toàn khi chạy tool
- `parallel_tool_calls=False`, hoặc cập nhật MongoDB bằng `$set`/`$push`/`$pull` từng trường thay vì ghi đè cả document.
- Giới hạn số vòng agent ↔ tools trong một lượt (`MAX_TOOL_CALLS_PER_TURN` đã có trong config).
- Cache chỉ bật cho tool đánh dấu rõ là thuần đọc và không phụ thuộc user (`cacheable=True`). Mặc định không cache.

## 6. Prompt và ngữ cảnh
- Profile chỉ đưa vào prompt một lần, dưới dạng gọn.
- Cache phần prompt tĩnh (system + prompt của bước) để tiết kiệm token.

## 7. Bộ nhớ và lịch sử
- Lưu lịch sử hội thoại một chỗ rõ ràng (Mongo hoặc checkpoint) và cho `/history` đọc đúng chỗ đó.
- Trí nhớ dài hạn và embed hội thoại chạy nền, không chặn tín hiệu `<eos>`.

## 8. Research / RAG
- Không chạy sub-agent nghiên cứu khi thiếu API key; báo lỗi rõ ràng thay vì để LLM tổng hợp số liệu bịa.
- Nạp dữ liệu knowledge base trước khi bật RAG.

## Thứ tự gợi ý
1. Chốt mô hình state (mục 1, 4) bằng ADR.
2. Dựng State 1 làm mẫu theo mục 2, 3, 5, kèm test cho guard.
3. Nhân rộng ra State 2–5, tái sử dụng prompt trong `archive/v1/app/prompts/states/`.
4. Bổ sung memory, research, RAG.
