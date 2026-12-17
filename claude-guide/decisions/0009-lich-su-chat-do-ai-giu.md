# 0009 — Nội dung hội thoại do AI-Service giữ, Backend chỉ lấy ra hiển thị

- **Ngày:** 2026-12-08 (người dùng chốt hướng); xác nhận Backend "sẽ sửa sau" ngày 2026-12-14
- **Trạng thái:** Đã chốt hướng; giai đoạn 2 (sửa Backend) chưa làm. Mở rộng [ADR 0006](0006-ai-service-luu-phien-chat-bang-mongo.md).

## Bối cảnh
- Backend tự lưu tin nhắn: bảng `ChatMessage` (`Backend/prisma/schema.prisma:140`), ghi trong `chat.repository.ts`, đọc ra ở `GET /chat/sessions/:sessionId/messages` (`chat.controller.ts:53`), rồi gửi lại `history` cho AI mỗi lượt.
- Người dùng: "mọi việc lưu session chat và lịch sử đều phải được AI service quản lý và BE sẽ lấy ra rồi hiển thị".

## Quyết định
Chia vai trò:

| | Backend (Postgres) | AI-Service (Mongo) |
|---|---|---|
| Giữ | Thông tin cuộc chat: `id`, `userId`, `attemptId`, `title`, `status`, ngày tạo | Tin nhắn, hồ sơ tư vấn, tóm tắt buổi |
| Vì | Kiểm quyền sở hữu, liệt kê cuộc chat, gắn với lần làm Holland | Nội dung AI cần đọc/ghi liên tục |

- Hiển thị: Frontend → Backend (kiểm quyền) → API nội bộ của AI (`GET /sessions/{id}/messages` có phân trang, `DELETE /sessions/{id}`; xác thực bằng token giữa hai service). Đường dẫn và tên collection là đề xuất, chưa chốt.
- Tin nhắn để hiển thị nằm ở collection riêng (`id`, `role`, `content`, `created_at`), không lấy từ dữ liệu nội bộ của agent.
- Triển khai 2 giai đoạn:
  1. **Chỉ làm AI:** AI tự lưu đủ và mở sẵn API lịch sử. Backend vẫn ghi Postgres như cũ (lưu hai nơi tạm thời).
  2. **Sửa Backend:** đọc lịch sử từ AI, bỏ ghi `ChatMessage`, bỏ gửi `history`, **thêm `user_id` vào frame** (`userId` đã có sẵn trong `chat.processor.ts`).
- Xóa: AI xóa dữ liệu trước, Backend xóa `ChatSession` sau (AI lỗi thì cuộc chat còn, xóa lại được).

## Hệ quả
- Sơ đồ luồng (4 tab: gửi tin, xem lịch sử, danh sách, xóa): [architecture/html/module-chat.html](../architecture/html/module-chat.html), bản online https://claude.ai/artifact/388gWg6xmKdwd2njLhzUVK.
- Quy tắc "không sửa Backend" trong `CLAUDE.md` vẫn giữ cho tới giai đoạn 2; người dùng tự sửa Backend sau.
