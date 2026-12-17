# 0006 — AI-Service tự lưu phiên chat bằng MongoDB

- **Ngày:** 2026-12-08
- **Trạng thái:** Đã chốt hướng và phương án checkpoint; còn mở: khóa định danh, schema

## Bối cảnh
- Backend lưu tin nhắn ở PostgreSQL rồi gửi lại `history` sang AI mỗi lượt: dữ liệu hội thoại nằm ở service khác và phải truyền qua lại liên tục. Backend chỉ để lấy context, không sửa.
- AI-Service hiện chỉ nhớ hội thoại qua checkpoint LangGraph trong Redis. Collection Mongo `chat_history` vẫn còn nhưng không ai ghi vào từ khi archive v1, nên `/api/v1/history` trả 404.
- Luồng tư vấn 5 bước cần lưu nhiều dữ liệu có cấu trúc (giỏ nghề, form nghề, form trường, trải nghiệm, kế hoạch) và kéo dài nhiều tuần.

## Quyết định
AI-Service **tự lưu phiên chat trong MongoDB** của mình (container `chatbot_mongo`), không dựa vào PostgreSQL của Backend.

## Lý do
- **Mỗi service tự quản lý dữ liệu của mình:** container AI giữ volume DB chat riêng (`mongodb_data` trong `docker-compose.yml`), không phải lưu ở PostgreSQL của Backend rồi truyền qua lại mỗi lượt.
- AI giữ được dữ liệu tư vấn của chính nó, không phụ thuộc vào cách Backend lưu.
- Mongo hợp với dữ liệu dạng tài liệu lồng nhau của hồ sơ tư vấn; hạ tầng đã có sẵn.

## Việc còn phải chốt
1. **Khóa định danh.** Backend chỉ gửi `sessionId`, không gửi `user_id`. Nếu khóa theo `sessionId` thì học sinh mở phiên chat mới sẽ mất tiến trình tư vấn. Cần tìm cách liên kết các phiên của cùng một học sinh mà không sửa Backend.
2. **Lưu những gì:** bản ghi tin nhắn, trạng thái tư vấn (bước hiện tại, dữ liệu từng bước), ảnh chụp điểm Holland lúc bắt đầu phiên.

## Đã đồng ý (2026-12-08)
- **Checkpoint LangGraph chuyển sang Mongo** (`langgraph-checkpoint-mongodb`, ghim phiên bản). Redis chỉ còn làm hạ tầng.
- **Hồ sơ tư vấn trong Mongo là nguồn sự thật duy nhất:** graph đọc từ đó, tool ghi vào đó.
- **`history` Backend gửi:** bỏ qua khi Mongo đã có dữ liệu phiên; chỉ dùng để khôi phục khi Mongo trống.

## Hệ quả
- Redis lùi về vai trò hạ tầng: rate limit, circuit breaker, hủy lượt.
- Volume `mongodb_data` trở thành dữ liệu quan trọng của AI-Service: cần kế hoạch sao lưu.
- Mục "`/history` trả 404" trong backlog được giải quyết theo hướng này.
