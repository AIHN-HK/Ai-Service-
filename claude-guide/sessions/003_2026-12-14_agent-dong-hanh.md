# Session 003 — Nghiệp vụ thực tế, prototype slot, chốt agent đồng hành trên OpenAI Agents SDK

- **Thời gian:** 2026-12-08 (chiều) → 2026-12-15
- **Service:** AI-Service (`chatbot-service/`); đọc Backend và `knowledge-ingestion-service/realdata/` để lấy context
- **Mục tiêu:** Chốt mô hình xử lý mới cho AI-Service bằng nghiệp vụ thật, kiểm bằng prototype.

## Việc đã làm

### 1. Lịch sử chat do AI giữ (2026-12-08) → [ADR 0009](../decisions/0009-lich-su-chat-do-ai-giu.md)
- Người dùng chốt: AI-Service giữ nội dung hội thoại, Backend chỉ lấy ra hiển thị. Đề xuất chia vai trò Backend/AI và triển khai 2 giai đoạn (giai đoạn 2 sửa Backend, thêm `user_id`).
- Trang sơ đồ container module chat: [architecture/html/module-chat.html](../architecture/html/module-chat.html).

### 2. Đọc nghiệp vụ thực tế (2026-12-14) → [tu-van-thuc-te-co-hoa.md](../nghiep-vu/tu-van-thuc-te-co-hoa.md)
- Biên bản họp với cô Hoa và 2 transcript tư vấn thật. Rút ra bảng quy tắc, trình tự một buổi, bước tự đánh giá % (không có trong PDF), cách chiếu Holland sang bản đồ ACT.
- Người dùng chốt biến tấu: trọng tâm là quản lý ngữ cảnh nhiều buổi và đánh giá mức hoàn thiện; không làm tính năng form cho bước 4–5; agent là người đồng hành, không giao nhiệm vụ.

### 3. Prototype slot (2026-12-14, nay ở `archive/prototype_slot/`)
- `prototype/counseling/`: 21 slot, code tính bước từ slot, mỗi lượt trích xuất → gộp có kiểm trích dẫn → tính bước/mở khóa → agent trả lời với "trọng tâm lượt này". Notebook chạy hành trình 4 phiên với học sinh giả lập; gpt-4o-mini.
- Dựng `data/act_map.json` từ PDF bằng `scripts/build_act_map.py`.
- 7 lần chạy: không vi phạm chốt chặn; sửa được nghề bịa, kẹt vì thiếu `quote`, gộp "Sử và Địa", kết thúc phiên sớm. Nhưng chưa tới bước 5–6, trích xuất còn yếu, và **hội thoại vụn, rập khuôn** ("Thật tuyệt khi…", nhảy chủ đề theo lệnh của code).
- Người dùng bác hướng này: "state machine và educate lại người dùng như này không ổn… vụn và phân mảnh".

### 4. Thiết kế agent đồng hành → [ADR 0007](../decisions/0007-agent-dong-hanh-thay-state-machine.md), [ADR 0010](../decisions/0010-buoi-va-ho-so-theo-hoc-sinh.md)
- Trang thiết kế: [architecture/html/agent-dong-hanh.html](../architecture/html/agent-dong-hanh.html).
- Một agent model mạnh tự dẫn dắt; code giữ bộ nhớ 3 tầng, chốt chặn trong tool, việc nền đo lường.
- Ranh giới buổi do AI tự phát hiện (gap ≥ 3h / `sessionId` mới), tóm tắt cuốn chiếu dựng sẵn, nén buổi dài tự động; không hỏi học sinh "mở chat mới không".
- Người dùng: Backend sẽ sửa sau (thêm `user_id`); dùng OpenAI Agents SDK; giữ vài điểm cốt lõi, còn lại linh hoạt; không xưng "em/cô" liên tục; không notebook, kiểm từng phần bằng file test.

### 5. Prototype `prototype/dong_hanh/` (2026-12-14 → 15) → [kiến trúc](../architecture/ai-service-agent-dong-hanh.md), [ADR 0008](../decisions/0008-openai-agents-sdk.md)
- Chuyển prototype slot (chưa track trong git) sang `archive/prototype_slot/` bằng `mv`. Sửa `.gitignore` (`!prototype/dong_hanh/data/*.json`) và đường ra của `scripts/build_act_map.py`.
- Cài `openai-agents==0.20.0` (thêm vào `requirements.txt`); `openai` 2.14 → 2.54.
- Viết package mới (14 file, ~1.4k dòng), 4 file unit test (25 test) và 5 file test live.
- Chạy live từng phần, sửa 6 lỗi phát hiện được (xem file kiến trúc). So `gpt-4.1` ở phần mở đầu: giữ `gpt-5.4-mini`.

## Trạng thái cuối session
- `python -m pytest tests/unit tests/test_ws_cancellation.py -q`: **88 pass, 1 fail sẵn** (`test_tc03`). Riêng `tests/unit`: 83 pass (58 cũ + 25 mới).
- Không sửa `app/`. Chưa commit: ngoài đợt archive đang stage từ session 001, còn chưa track `prototype/`, `archive/prototype_slot/`, `scripts/`, `tests/live/`, 4 test unit mới, `claude-guide/`; sửa `.gitignore`, `requirements.txt`.
- Thư mục `claude-guide/` hiện nằm trong `chatbot-service/`, trong khi `Workspace/CLAUDE.md` và ADR 0005 ghi nó ở cấp workspace → link trong `CLAUDE.md` đang lệch.
- Memory của Claude: thêm quy ước "kiểm prototype bằng file test từng phần, không notebook".

## Việc tiếp theo
1. Chạy live lại phần mở đầu sau chỉnh cuối của prompt.
2. Giữ kết quả tool trong lịch sử buổi để bớt token ở phần bản đồ; kiểm các mốc 4–6 (trường, trải nghiệm, kế hoạch) với LLM thật.
3. Bộ đánh giá (persona từ transcript, rubric, ablation) để có số liệu cho đồ án.
4. Đưa vào `app/`: nối WS theo contract, `Store` Mongo, việc nền sau `end`.
5. Hỏi cô Hoa thứ tự Trải nghiệm / Kế hoạch.
