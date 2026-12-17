# 0014 — Agent theo 5 bước có trạng thái, hồ sơ là các ô định sẵn, prompt 3 lớp

- **Ngày:** 2026-12-16
- **Trạng thái:** Đã chốt và cài trong `app/` (chưa commit). Thay một phần [ADR 0007](0007-agent-dong-hanh-thay-state-machine.md): agent vẫn trò chuyện tự do, nhưng có bước và ô hồ sơ. Sửa phần "học sinh được sửa gì" của [ADR 0012](0012-hanh-trinh-luu-o-ai-service.md).

## Bối cảnh
Agent bản 2026-12-15 có các vấn đề sau:
- dẫn dắt cứng, hay hỏi dồn;
- giấu kết quả Holland tới khi học sinh "đoán" xong;
- hồ sơ là ghi chép tự do, nên trang web không biết hiển thị theo khung nào;
- một LLM chấm tiến độ, kết quả lúc lên lúc xuống;
- biểu mẫu nghề và kế hoạch không khớp slide nghiệp vụ của cô Hoa (`realdata/kakaka1.pdf`).

Người dùng muốn:
- agent nói chuyện tự do nhưng có "neo";
- hồ sơ có khung cố định, hiện trên trang Hành trình;
- làm đúng 5 bước của slide.

## Quyết định
- **Bước:** `current_step` 0–6, lưu trong hồ sơ: 0 làm quen, 1–5 theo slide, 6 xong.
  - Chỉ đổi qua tool `chuyen_buoc`, khi học sinh đồng ý trong lượt đó.
  - Từ bước 0 chỉ sang được bước 1. Đi tới từng bước một. Bước chưa vững vẫn cho sang nếu học sinh muốn (ghi log "sớm"). Lùi lúc nào cũng được. Sang 6 chỉ khi kế hoạch vững.
- **Hồ sơ = các ô định nghĩa trong `app/prompts/companion/ho_so.yaml`:**
  - 10 ô bước 1;
  - 3 ô thư ký điền cho mỗi nghề;
  - biểu mẫu nghề 11 mục;
  - quyết định;
  - bảng SMART;
  - ngưỡng "vững".

  Code đọc cấu trúc từ yaml.
- **Tiến độ "vững" tính bằng code** (`progress.py`). Bỏ LLM chấm.
- **Prompt 3 lớp:** `system.md` cố định, thẻ của bước hiện tại, bản tin dựng mỗi lượt. Bản tin báo khi bước đã đủ để agent mời sang bước sau.
- **Câu chào cố định** (`welcome.md`). Ở bước 0, cuối mỗi câu trả lời agent hỏi "sẵn sàng chưa".
- **Bỏ giấu Holland:** kết quả luôn có trong bản tin và được đưa ra như câu hỏi để học sinh tự kiểm chứng.
- **Lạc đề:** luôn kết bằng một câu nối nhẹ về hành trình, trừ lượt nhạy cảm (xem [ADR 0015](0015-guard-an-toan-truoc-agent.md)).
- **Buổi mới** khi qua ngày (giờ VN), nghỉ ≥ 3 giờ, hoặc mở cuộc chat khác. Không thêm bộ hẹn giờ tự tóm tắt khi nghỉ: tóm tắt cuốn chiếu sau mỗi lượt, chốt khi sang buổi mới.
- **Lưu biểu mẫu trên web** được ghi vào `cap_nhat_web`. Lượt sau, bản tin có mục "MỚI TRÊN WEB".
- **Thư ký chạy nền** điền ô. LLM chỉ đề xuất; code kiểm trích dẫn, chặn trùng, không ghi đè mục học sinh đã sửa. Thư ký cũng tự bắt việc hẹn.

## Lý do
- Ô cố định thì trang web, bản tin, thư ký và tiêu chí "vững" dùng chung một định nghĩa.
- Đổi ô hay ngưỡng chỉ cần sửa yaml.
- Trạng thái bước rõ ràng giúp agent bám đúng việc. Còn chuyện chuyển hay không do học sinh quyết, nên không thành state machine cứng.
- Code tính tiến độ thì kết quả ổn định và kiểm chứng được bằng unit test.

## Hệ quả
- API REST đổi:
  - `/facts` → `/slots/{slot}`;
  - thêm `/basket/{name}/form`, `/basket/{name}/reason`, `/decision`;
  - `/forms/plan` dùng schema SMART.

  `FE-HANDOFF.md` đã cập nhật.
- Dữ liệu test cũ trong Mongo dev (`journeys`, `chat_messages`) đã xóa.
- Tool `record_holland_hypothesis` và `view_holland_result` bị bỏ. Bản đồ nghề và rổ không còn cổng chặn.
- Chất lượng hồ sơ phụ thuộc thư ký. Ngày 2026-12-16 đã phải đổi model thư ký ([ADR 0017](0017-model-va-van-phong-agent.md)).
