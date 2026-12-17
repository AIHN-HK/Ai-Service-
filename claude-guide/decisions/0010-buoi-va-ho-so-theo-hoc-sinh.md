# 0010 — AI-Service tự phát hiện ranh giới "buổi"; hồ sơ lưu theo học sinh

- **Ngày:** 2026-12-14
- **Trạng thái:** Đã chốt; cài trong `prototype/dong_hanh/buoi.py`. Chờ Backend gửi `user_id` ([ADR 0009](0009-lich-su-chat-do-ai-giu.md)).

## Bối cảnh
- Tư vấn thật kéo dài nhiều buổi, có việc về nhà ([tu-van-thuc-te-co-hoa](../nghiep-vu/tu-van-thuc-te-co-hoa.md)). Agent cần biết "học sinh vừa quay lại sau 2 ngày" để chào lại và hỏi việc đã hẹn.
- Backend mở WS mới mỗi lượt và không báo khi nào hết phiên. Frame chỉ có `sessionId`, không có `userId`; học sinh tạo được nhiều cuộc chat.
- Người dùng hỏi có nên làm như Claude: lâu không chat thì hỏi "có muốn mở chat mới không".

## Quyết định
Tách 3 khái niệm:

| Tên | Là gì | Ai quản lý |
|---|---|---|
| **Cuộc chat** | Một `sessionId` của Backend | Backend |
| **Buổi** | Một lần học sinh ngồi nói chuyện (như một buổi gặp tư vấn viên) | AI-Service tự phát hiện |
| **Hồ sơ** | Mọi điều đã biết về học sinh, xuyên mọi buổi và cuộc chat | AI-Service, khóa theo `student_id` (= `user_id` khi Backend gửi) |

- **Phát hiện lười khi tin mới đến:** cách tin trước ≥ 3 giờ (`GAP`, cấu hình được), hoặc `sessionId` mới → đóng buổi cũ, mở buổi mới. Không hẹn giờ, không cần Backend báo.
- **Đóng buổi không tốn thời gian:** tóm tắt cuốn chiếu của buổi được người ghi chép cập nhật sau mỗi lượt, nên đóng buổi chỉ là đánh dấu và chụp lại trạng thái 6 mốc.
- **Không hỏi học sinh** có muốn mở chat mới không: mở mới hay chat tiếp thì agent nhớ như nhau; contract cũng không có frame cho nút đó.
- **Nén buổi dài tự động:** quá 30 lượt chưa nén thì tóm phần đầu, giữ nguyên văn 10 lượt cuối. Học sinh không thấy.
- Agent chỉ nhận tin nhắn của buổi hiện tại + bản tin; buổi cũ thì tự tìm bằng tool. Ngữ cảnh không phình theo số buổi.

## Hệ quả
- Không có `user_id` thì hồ sơ chỉ sống trong một cuộc chat. Prototype giả định đã có `student_id`.
- Có thể thử `GAP` 1/3/6 giờ trong bộ đánh giá.
- Sau này có thể hiện vạch "Buổi 2 · 15/12" trên giao diện khi Backend đọc lịch sử từ AI (không bắt buộc).
