# 0017 — Model cho agent, thư ký, guard; văn phong dài hơn có câu hỏi dẫn dắt

- **Ngày:** 2026-12-16
- **Trạng thái:** Đã chốt cho giai đoạn thử. Đánh giá lại khi có golden set và số đo chi phí thật.

## Bối cảnh
- Bản đầu trả lời ngắn (trung vị 73 từ). Người dùng nhận xét: học sinh đã quen các ứng dụng AI nói chuyện hấp dẫn, trả lời cụt sẽ không giữ được các bạn.
- Agent còn nói "nhóm C" mà không giải thích.
- `agent_temperature: 0.5` trong config thực ra chưa bao giờ có tác dụng. `gpt-5.4-mini` là model reasoning, và với effort `low` API trả lỗi 400 khi gửi `temperature`.
- Thư ký dùng `gpt-5.4-nano` gộp nhiều ý thành một, ghi sai ô, và có lượt bỏ sót.

## Quyết định
- **Agent:** `gpt-5.4-mini`, `agent_reasoning_effort: none`, `agent_temperature: 0.8`. API chỉ nhận `temperature` khi effort = `none`; `model_settings()` xử lý điều kiện này.
- **Văn phong** (`system.md`): mỗi lượt có 3 phần, thường 4–8 câu:
  1. đáp lại chi tiết học sinh kể;
  2. thêm một góc nhìn có ích;
  3. một câu hỏi dẫn dắt có gợi ý sẵn 2–3 hướng.

  Không dùng chữ cái nhóm Holland. Holland được nói trong một lượt riêng, gọi nhóm bằng tên kèm một câu đời thường. Không bắt chước nguyên buổi tư vấn của cô Hoa, vì đó là người nói với người.
- **Thư ký:** `gpt-5.4-mini` (effort `low`), kèm luật prompt: mỗi ý một mục; cảm nhận Holland vào `holland_phan_hoi`; không ghi quyết định hay điểm thi vào ô; nhờ làm bài không phải sở thích.
- **Guard:** giữ `gpt-5.4-nano`, có khóa riêng `guard_model`.

## Lý do (số đo ngày 2026-12-16)
- Độ dài câu trả lời trong kịch bản happy:
  - trước: 24 / 73 / 154 từ (ít nhất / trung vị / nhiều nhất);
  - sau: 97 / 184 / 372 từ.

  Không còn chữ cái nhóm trần.
- So sánh thư ký trên 3 lượt mẫu, mỗi lượt chạy 3 lần:

| Lượt mẫu | nano | gpt-4o-mini | gpt-5.4-mini + luật mới |
|---|---|---|---|
| Hai sở thích trong một tin | gộp, 3/3 | tách, 3/3 | **tách, 3/3** |
| Cảm nhận về Holland | đúng ô, 3/3 | đúng ô, 1/3 | **đúng ô, 3/3** |
| Lý do, lợi thế, khó khăn với nghề | đủ, nhưng rải sang ô bước 1 | đủ, gọn | **đủ** |

- Giá mỗi 1M token (input / output):
  - `gpt-5.4-mini`: $0.75 / $4.50;
  - `gpt-5.4-nano`: $0.20 / $1.25;
  - `gpt-4o-mini`: $0.15 / $0.60.

  Ước tính khoảng $0.01 mỗi lượt; agent chiếm phần lớn.

## Hệ quả
- **Lỗi mới với effort `none` và temperature 0.8:** agent có lúc gợi ý nghề ("rất đáng để bạn đưa vào rổ"), và có lượt dài khoảng 370 từ. Cần siết thẻ bước 2 và giới hạn độ dài. Nếu không được thì quay về effort `low` (khi đó mất temperature).
- Một trang tổng hợp giá ghi `gpt-5.4-nano` đã deprecated từ 11/2026. Cần kiểm trên trang giá chính thức; nếu đúng thì đổi `guard_model`.
- Chi phí tăng theo độ dài câu trả lời. Cần đo token thật trên log.
