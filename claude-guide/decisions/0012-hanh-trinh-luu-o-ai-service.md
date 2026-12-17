# 0012 — Hành trình lưu ở AI-Service (Mongo), Backend gọi qua REST nội bộ

- **Ngày:** 2026-12-15
- **Trạng thái:** Đã chốt; đã cài trong `app/` (chưa commit). Phần dữ liệu hồ sơ (ghi chép tự do, giả thuyết Holland) và endpoint `/facts` đã thay bởi [ADR 0014](0014-agent-5-buoc-o-ho-so-3-lop-prompt.md). Cụ thể hóa giai đoạn 2 của [ADR 0009](0009-lich-su-chat-do-ai-giu.md) và [ADR 0010](0010-buoi-va-ho-so-theo-hoc-sinh.md).

## Bối cảnh
- Dữ liệu hành trình ([ADR 0011](0011-trang-hanh-trinh-thay-uc5-7.md)) phần lớn không có cấu trúc cố định: ghi chép có trích dẫn, giả thuyết Holland, rổ nghề, form, buổi, việc hẹn. Agent đọc và ghi nó mỗi lượt.
- Đưa dữ liệu này vào Prisma/PostgreSQL thì mỗi lần đổi schema phải sửa cả hai service.

## Quyết định
- **Một document Mongo cho mỗi học sinh**, collection `journeys`, `_id` = `student_key`. Ghi theo `revision` (compare-and-set); lệch thì báo xung đột.
- **Tin nhắn chat** lưu ở collection `chat_messages`, mỗi lượt 2 bản ghi: học sinh và agent. AI-Service là nguồn lịch sử. Backend ngừng ghi `ChatMessage` và ngừng gửi `history`.
- **Buổi và hồ sơ theo học sinh**, không theo `attemptId` hay `sessionId`:
  - `student_key` = `user-{user_id}`. Khi Backend chưa gửi `user_id` thì tạm dùng `session-{sessionId}`.
  - Một học sinh có thể có nhiều cuộc chat; buổi do AI tự cắt (gap 3 giờ hoặc `sessionId` mới).
- **Frame WS** thêm trường tùy chọn `user_id`. Bốn loại frame giữ nguyên. Khi agent đang gọi tool, cứ 10 giây AI gửi `token` rỗng để Backend không cắt vì im lặng 30 s.
- **`profile_json.career_context`** (gợi ý nghề của Backend) không đưa vào bản tin; theo ADR 0011, gợi ý tự động bị bỏ. AI lưu lại nhưng không dùng.
- **REST nội bộ** `/api/v1/journey/{student_key}/…`, xác thực bằng header `X-Internal-Key` (= `INTERNAL_API_KEY`; để trống thì chỉ cho phép ở dev). Mọi lệnh sửa gửi kèm `revision`.

| Mã lỗi | Khi nào | Phía gọi nên làm |
|---|---|---|
| 409 | `revision` cũ | Tải lại rồi sửa lại |
| 404 | Không có hành trình / mục cần sửa | — |
| 422 | Dữ liệu sai hoặc sửa bị cấm (ví dụ thêm nghề khi rổ đầy) | Báo lỗi cho học sinh |
| 423 | Đang có lượt chat giữ khóa học sinh | Thử lại sau vài giây |

- **Học sinh được sửa:** ghi chép (thêm/sửa/xóa; sửa thì đánh dấu `edited_by_student`), rổ nghề và form tìm hiểu, form 3–5, đánh dấu việc hẹn đã xong.
- **Học sinh không được sửa:** trạng thái các bước, trích dẫn, tóm tắt buổi, giả thuyết Holland của agent.

## Lý do
- Agent và web đọc cùng một nguồn; schema đổi chỉ cần sửa trong AI-Service.
- Khóa theo học sinh (Redis) và `revision` đảm bảo bộ ghi chép chạy nền không đè lên chỗ học sinh vừa sửa trên web.

## Hệ quả
- Backend cần biến `AI_HTTP_URL` và `INTERNAL_API_KEY`, cùng một module proxy. Phải chuyển tiếp nguyên mã 409/422/423.
- Xóa tài khoản phải gọi `DELETE /journey/{key}` (xóa hành trình và tin nhắn).
- Chưa có API xóa một cuộc chat riêng lẻ (ADR 0009 từng định `DELETE /sessions/{id}`).
- Không còn checkpoint LangGraph trong Redis. Redis giờ chỉ dùng cho khóa, rate limit, circuit breaker và kênh hủy.
