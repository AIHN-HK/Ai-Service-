# 0016 — Luồng web: phải đăng nhập mới dùng; làm trắc nghiệm xong mới chat

- **Ngày:** 2026-12-16
- **Trạng thái:** Đã chốt về luồng. Frontend chưa làm; mô tả cho bạn FE ở `Workspace/FE-HANDOFF.md`. Bổ sung [ADR 0011](0011-trang-hanh-trinh-thay-uc5-7.md).

## Bối cảnh
- Header Frontend hiện có 8 mục (Trắc nghiệm, Nghề phù hợp, Chọn mục tiêu, Lộ trình, Nghề nghiệp, Hỏi AIHN, Về AIHN, Quản trị), bấm vào thấy rối.
- Khách vãng lai làm trắc nghiệm được, nhưng sau đó phải "nhận bài làm" khi đăng nhập.

## Quyết định
- **Chưa đăng nhập: chỉ có 2 tab**, Trang chủ (landing page) và Tra cứu nghề. **Bỏ trắc nghiệm cho khách.**
- **Đã đăng nhập: 5 tab:**
  - Trang chủ;
  - Tra cứu nghề (thêm nút "Thêm vào rổ nghề");
  - Trắc nghiệm;
  - Hành trình hướng nghiệp;
  - Trò chuyện với AIHN.
- **Trắc nghiệm làm một lần, xong mới chat được.** Hành trình và Chat bị khóa (có nút "Làm trắc nghiệm") tới khi có kết quả. Kết quả test được gửi cho agent mỗi lượt.
- **Bỏ** các trang Nghề phù hợp, Chọn mục tiêu, Lộ trình, Hồ sơ của tôi; thay bằng trang Hành trình. Trang "Về AIHN" gộp vào landing page.
- **Trang admin làm lại toàn bộ** (chưa thiết kế).

## Lý do
- Hồ sơ Hành trình là sản phẩm chính và gắn với tài khoản, nên khách không có gì để giữ.
- Agent cần kết quả Holland ngay từ lượt đầu.

## Hệ quả
- Backend cần chặn chat khi chưa có kết quả trắc nghiệm, và gắn phiên chat theo học sinh thay vì theo `attemptId`.
- Các câu hỏi còn mở về trang chủ, admin, tra cứu: `Workspace/VIEC-CAN-QUYET.md` phần C.
