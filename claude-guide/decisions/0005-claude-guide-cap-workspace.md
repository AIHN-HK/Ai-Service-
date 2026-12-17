# 0005 — Đưa Claude Guide lên cấp workspace

- **Ngày:** 2026-12-08
- **Trạng thái:** Đã áp dụng

## Bối cảnh
`claude-guide/` ban đầu được tạo trong `chatbot-service/` (chưa commit). Việc làm lại AI-Service phụ thuộc vào Backend (client duy nhất qua WebSocket) và ETL-Service (nguồn dữ liệu Qdrant cho RAG), nên ghi chép chỉ trong một repo thì thiếu bức tranh chung.

## Quyết định
- Chuyển `chatbot-service/claude-guide/` lên `Workspace/claude-guide/`, xóa bản trong `chatbot-service/` (bản đó chưa từng được commit).
- Thêm `Workspace/CLAUDE.md` làm điểm vào cho mỗi session Claude Code mở ở cấp workspace.
- Tài liệu riêng của AI-Service được đổi tên với tiền tố `ai-service-` (kiến trúc) hoặc đặt trong `conventions/ai-service.md`. Các ADR, review, session cũ giữ nguyên nội dung.
- Thêm `architecture/system-overview.md` mô tả 3 service và contract giữa chúng.

## Lý do
- Một chỗ duy nhất để đọc trước khi làm việc, dù sửa service nào.
- Contract giữa các service được ghi ở nơi cả 3 cùng thấy.

## Hệ quả
- Guide không nằm trong git của repo nào; chỉ đồng bộ qua OneDrive. Người clone riêng repo AI-Service sẽ không thấy guide.
- Đường dẫn trong các tài liệu AI-Service cũ được hiểu là tính từ `chatbot-service/`.
