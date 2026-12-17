# 0022 — Một khung chat cho mỗi học sinh; Backend không lưu tin nhắn

- **Ngày:** 2026-12-17
- **Trạng thái:** Đã chốt, Backend đã làm (nhánh `feat/hanh-trinh-ai-service`, chưa merge). Frontend chưa làm. Trả lời câu C8, C9 trong `Workspace/VIEC-CAN-QUYET.md`. Thay phần "danh sách cuộc chat, xóa một cuộc chat" của [ADR 0009](0009-lich-su-chat-do-ai-giu.md); hoàn tất giai đoạn 2 của ADR 0009 và phần Backend của [ADR 0012](0012-hanh-trinh-luu-o-ai-service.md).

## Bối cảnh
- Hành trình và các buổi tư vấn đã gắn theo học sinh ([ADR 0010](0010-buoi-va-ho-so-theo-hoc-sinh.md)). AI-Service tự chia buổi (nghỉ ≥ 3 giờ) và tóm tắt từng buổi.
- Backend vẫn tạo nhiều `ChatSession`, mỗi cuộc gắn một bài test, tự lưu `ChatMessage` và gửi `history`. AI-Service chưa có API xóa một cuộc chat.
- Claude đề xuất một khung chat; người dùng đồng ý ("bạn thấy nên để như nào").

## Quyết định
- **Một khung chat cho mỗi học sinh.** Mọi lần kết nối socket mở lại cùng một `ChatSession` (`attemptId = null`). Bỏ danh sách cuộc chat, nút "+ Cuộc mới", nút xóa cuộc chat.
- Ranh giới giữa các buổi hiện bằng dòng phân cách "Buổi N · ngày" trong khung chat (theo `session_no` của AI). Danh sách buổi kèm tóm tắt nằm ở trang Hành trình.
- Lịch sử chat chỉ ở AI-Service (Mongo `chat_messages`). Backend không ghi `ChatMessage`, không gửi `history`, đọc qua `GET /api/v1/journey/messages` (phân trang 30–50 tin bằng `before`).
- Frame gửi AI có `user_id`; `profile_json` để trống.
- Xóa dữ liệu chat chỉ qua "Làm lại từ đầu" ([ADR 0021](0021-trac-nghiem-5-moc-mot-bai.md)) hoặc xóa tài khoản.
- Token rỗng (keepalive của AI) vẫn chuyển lên Frontend; Frontend không vẽ nhưng dùng để đặt lại bộ đếm 35 s.

## Lý do
- Hồ sơ là một cho mỗi học sinh. Nhiều cuộc chat chỉ tạo cảm giác "cuộc mới thì bắt đầu lại", trong khi agent vẫn nhớ mọi thứ.
- Không cần làm API xóa từng cuộc ở AI-Service; xóa một phần lịch sử cũng làm hồ sơ (đã trích từ lịch sử đó) không còn khớp.
- Một nguồn lịch sử duy nhất tránh hai bản lệch nhau.

## Hệ quả
- Frontend bỏ cột danh sách cuộc chat; tải lịch sử từng trang từ `/journey/messages`.
- Trong lúc Frontend chưa chuyển, Backend giữ tạm `GET /chat/sessions` (1 phiên) và `GET /chat/sessions/:id/messages` (200 tin mới nhất, hình dạng cũ, lấy từ AI).
- Lượt bị dừng giữa chừng không được AI lưu (cả câu hỏi): tải lại trang thì lượt đó biến mất.
- Bảng `ChatMessage` còn trong schema, xóa khi Frontend đã chuyển hẳn.
