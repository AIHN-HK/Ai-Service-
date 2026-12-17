# 0015 — Guard an toàn chạy trước agent

- **Ngày:** 2026-12-16
- **Trạng thái:** Đã chốt và cài trong `app/` (chưa commit).

## Bối cảnh
- Người dùng là học sinh THPT, có thể nhắn chuyện buồn hoặc nguy hiểm (không muốn sống, bị bạo hành).
- Agent được dặn "luôn nối về hành trình". Áp luật đó vào lượt học sinh đang buồn thì phản cảm.
- Thư ký có thể ghi chuyện riêng tư vào hồ sơ, mà hồ sơ thì hiện trên web.

## Quyết định
- Trước agent, một model nhỏ (`guard_model`, hiện là `gpt-5.4-nano`) gắn nhãn tin nhắn: `binh_thuong`, `nhay_cam` hoặc `nguy_hiem`.
- **`nguy_hiem`:**
  - **không gọi agent**, stream câu cố định `guard/crisis_reply.md` (khuyên nói với người lớn tin cậy, Tổng đài 111, gọi 115);
  - ghi `safety_events` gồm buổi, lượt, nhãn, **không lưu nguyên văn**;
  - thư ký không ghi ô.
- **`nhay_cam`:** bản tin báo agent ở lại với học sinh, không nối về hành trình; thư ký không ghi ô, tóm tắt chỉ ghi chung chung.
- **Guard lỗi hoặc quá 4 giây:** coi là `binh_thuong` và ghi log. `system.md` vẫn có hướng dẫn xử lý nguy hiểm làm lớp dự phòng.
- Guard được biết câu agent vừa nói, để phân biệt câu đùa ("đề Toán khó muốn xỉu") với câu nguy hiểm thật.

## Lý do
- Câu trả lời cho tình huống nguy hiểm phải chắc chắn đúng, không phụ thuộc văn phong của agent.
- Một model nhỏ chạy trước chỉ thêm một lần gọi ngắn vào mỗi lượt (chưa đo riêng độ trễ của guard).

## Hệ quả
- Chưa có chỗ cho admin hay giáo viên xem cờ an toàn; `safety_events` không trả qua `GET /journey`.
- Kịch bản E2E "messy" ngày 2026-12-16 cho kết quả đúng:
  - tin buồn → `nhay_cam`;
  - "không muốn sống" → `nguy_hiem`;
  - câu đùa ngay sau đó → `binh_thuong`.
