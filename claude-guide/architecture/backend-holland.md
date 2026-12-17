# Backend — Chấm điểm Holland và dữ liệu gửi sang AI

Đọc ngày 2026-12-08 (Backend `main` = `aa1679b`), chỉ để lấy context, không sửa. Đường dẫn tính từ `Backend/src/modules/`.

## Luồng làm bài

1. **Tạo lần làm** (`test-session/test-session.repository.ts`): lấy **toàn bộ 108 câu** (18 câu × 6 nhóm), kiểm tra bộ đề đủ (`assessment/question-bank.ts`), chụp lại `questionSet` và `priorityOrder` (thứ tự ưu tiên 6 nhóm do admin cấu hình, bảng `Priority`) vào `Attempt`.
2. **Nộp bài** (`answer/answer.service.ts`, `submit-v2`): mỗi câu là ô tích **có/không**. Phải nộp đủ số câu, không trùng, ít nhất 1 ô được tích. Có khóa Redis chống nộp trùng.
3. **Tính điểm** (`assessment/domain/score-calculator.service.ts`): mỗi ô tích = **1 điểm** cho nhóm của câu đó → điểm mỗi nhóm 0–18. Mỗi câu có `dimension` = `PERSONA` / `ABILITY` / `INTEREST`, tương ứng "Tôi là người… / Tôi có thể… / Tôi thích…" trong PDF, nhưng **không dùng khi tính điểm**.
4. **Top code** (`assessment/domain/rank-scores.ts`): xếp điểm giảm dần, **hòa điểm thì phá hòa theo `priorityOrder`**, lấy 3 nhóm đầu → `topCode` (vd. `"AES"`). Lưu `Result` (scoreR…scoreC, topCode) và snapshot câu trả lời.

## Phân loại trường hợp đặc biệt (`assessment/domain/analyze-riasec.ts`)

Quy điểm về thang 18 theo snapshot, rồi xét theo thứ tự:

| Kết quả | Điều kiện trong code | So với PDF |
|---|---|---|
| `ALL_HIGH` | Cả 6 nhóm trong 12–18 | Khớp |
| `ALL_LOW` | Cả 6 nhóm trong 0–6 | PDF ghi 3–6, gần khớp |
| `OPPOSITE` (`R_S`, `I_E`, `A_C`) | **2 nhóm đứng đầu trong top code là cặp đối lập** | PDF đòi 2 nhóm đối lập **cao ngang nhau**. Code không kiểm chênh lệch điểm: R=15, S=8 vẫn tính là đối lập nếu S đứng thứ 2 |
| `NORMAL` | Còn lại | |

Nội dung diễn giải lấy từ bảng `HollandCase` (theo `condition`) và bảng phân tích theo mã nhóm đầu.

Lưu ý: phân loại này **chỉ chạy khi xem lịch sử bài làm**, **không** được gửi sang AI.

## Dữ liệu gửi sang AI mỗi lượt chat (`chat/chat-context.builder.ts`)

- **Mỗi phiên chat gắn với đúng 1 lần làm Holland** (`ChatSession.attemptId`), nghĩa là học sinh **đã làm test trước khi chat**.
- `test_json`:
  ```json
  { "ranked": [{"type":"A","score":15,"rank":1}, ...],
    "scores": {"R":..,"I":..,"A":..,"S":..,"E":..,"C":..},
    "top3": ["A","E","S"], "top_code": "AES" }
  ```
  Không có loại trường hợp đặc biệt. Muốn dùng thì AI phải tự tính lại.
- `profile_json.career_context` (`career/career-progress.service.ts` `advisorContext`): hồ sơ nghề nghiệp của người dùng, nghề mục tiêu (nếu có) kèm khoảng cách kỹ năng, và **3 nghề gợi ý đầu** của lần gợi ý gần nhất.

## Gợi ý nghề (`career/domain/scoring.ts`, `aihn-riasec-2.0.0`)

- Danh mục **O\*NET 31.0: 923 nghề**, mỗi nghề có vector RIASEC và yêu cầu kỹ năng.
- Gợi ý theo Holland: **tương quan Pearson** giữa điểm RIASEC của học sinh và vector của nghề (so **hình dạng**, không so độ lớn) → top 10 nghề.
- Công thức tổng quát: RIASEC 0.65 + kỹ năng tự đánh giá 0.25 + sở thích 0.10, có tính khoảng cách kỹ năng để lập nhiệm vụ.

## Hệ quả cho thiết kế AI-Service

1. **Bước làm test Holland không cần nằm trong hội thoại.** Khi chat bắt đầu, điểm đã có sẵn trong `test_json`. Luồng v1 (bảo học sinh thoát ra làm test, chờ quay lại) không còn phù hợp.
2. **Trường hợp đặc biệt phải tính lại phía AI**, và nên tính theo đúng PDF (đối lập phải *ngang nhau*), chứ không chép logic `OPPOSITE` của Backend.
3. **Hai hệ phân loại nghề khác nhau:** PDF dùng Bản đồ ACT (6 khối, 26 nhóm A–Z); Backend dùng O\*NET 923 nghề với tương quan RIASEC. Cần chốt bot dẫn học sinh theo hệ nào, hoặc ánh xạ giữa hai hệ.
4. Hòa điểm bị phá bằng thứ tự ưu tiên admin cấu hình, nên `top_code` có thể che mất việc 2 nhóm bằng điểm. AI nên đọc `scores`, không chỉ đọc `top_code`.
