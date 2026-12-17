# 0011 — Trang "Hành trình hướng nghiệp" thay UC-05/06/07; chat lấp bước 1–2, học sinh tự điền bước 3–5

- **Ngày:** 2026-12-15
- **Trạng thái:** Đã chốt. AI-Service đã có dữ liệu và API ([ADR 0012](0012-hanh-trinh-luu-o-ai-service.md)). Backend và Frontend chưa làm ([việc BE/FE](../backlog/2026-12-16_viec-be-fe.md)).

## Bối cảnh
- Báo cáo của nhóm (`realdata/AIHN.pdf`) có UC-05 Gợi ý nghề, UC-06 Hồ sơ kỹ năng/mục tiêu, UC-07 Lộ trình. Backend và Frontend đã làm các UC này bằng luật cố định (`career-progress.service.ts`, các trang Nghề phù hợp, Hồ sơ, Lộ trình).
- Agent đồng hành ([ADR 0007](0007-agent-dong-hanh-thay-state-machine.md)) đi theo quy trình 5 bước của cô Hoa: hiểu mình, tìm hiểu nghề, tìm trường, trải nghiệm, kế hoạch. Nếu giữ nguyên UC-05/06/07 thì web và chat làm cùng một việc theo hai cách khác nhau.
- Nhưng ép mọi thứ qua chat thì quá cứng: học sinh không ngồi chat để điền bảng 25 trường hay kế hoạch 12 tháng.

## Quyết định
- **Giữ:** UC-01..04 (tài khoản, trắc nghiệm Holland, kết quả, tra cứu danh mục nghề).
- **Bỏ:** Nghề phù hợp (gợi ý tự động), hồ sơ kỹ năng/mục tiêu, Lộ trình tự sinh.
- **Thêm:** một trang **Hành trình hướng nghiệp** gồm 5 bước của quy trình. Mỗi bước hiện trạng thái (chưa bắt đầu / đang làm / đã rõ) và còn thiếu gì.

| Bước | Ai lấp | Nội dung trên web |
|---|---|---|
| 1. Hiểu bản thân + Holland | Chat (bộ ghi chép), học sinh sửa được | Các ghi chép theo nhóm (sở thích, điểm mạnh, giá trị, hoàn cảnh…) |
| 2. Tìm hiểu nghề | Chat thêm nghề vào rổ (2–5 nghề); học sinh tự thêm/bớt và điền 9 mục tìm hiểu | Rổ nghề + form tìm hiểu từng nghề |
| 3. Tìm trường | Học sinh tự điền | Bảng ≤ 5 trường mỗi nghề |
| 4. Trải nghiệm | Học sinh tự điền | Form trải nghiệm, tự chấm mức hợp 1–10 |
| 5. Kế hoạch | Học sinh tự điền | Cam kết nghề/trường, việc theo tháng |

- Làm xong Holland thì **bắt buộc vào chat**: phần chat là nơi lấp bước 1–2.
- Agent đọc form 3–5 (tool `read_student_forms`) để hỏi han và nhắc. Agent không tự điền form.
- **Giữ trang tra cứu nghề** (danh mục O\*NET của Backend). Lệch giữa danh mục này và bản đồ ACT agent dùng: chấp nhận, không đồng bộ.

## Lý do
- Một nơi duy nhất thể hiện tiến trình, đúng quy trình nghiệp vụ.
- Chat làm phần cần trò chuyện (hiểu mình, cân nhắc nghề). Web làm phần dạng bảng biểu.
- Gợi ý nghề tự động mâu thuẫn với nguyên tắc "không áp đặt" của cô Hoa.

## Hệ quả
- Backend: các endpoint gợi ý nghề, hồ sơ nghề, mục tiêu/lộ trình (`CareerGoal`, `GoalTask`) ngừng dùng. Thêm proxy tới API hành trình của AI-Service.
- Frontend: bỏ menu Nghề phù hợp và Lộ trình, thêm trang Hành trình. Bỏ dòng "Trao đổi ở đây không tự thay đổi hồ sơ hay tiến độ" ở trang chat.
- Báo cáo đồ án cần sửa phần UC-05/06/07 cho khớp.
