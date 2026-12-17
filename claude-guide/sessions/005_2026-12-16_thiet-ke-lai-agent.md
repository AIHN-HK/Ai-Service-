# Session 005 — Chạy Docker, chốt luồng web, thiết kế lại agent, test E2E

- **Thời gian:** 2026-12-16 (một phiên dài, có hai lần tóm tắt ngữ cảnh)
- **Service:**
  - AI-Service (`chatbot-service/`): sửa code;
  - Frontend: chỉ chạy `pnpm dev` để xem giao diện hiện tại, không sửa;
  - Backend, ETL: không đụng.
- **Mục tiêu:**
  - chạy được AI-Service với Mongo/Redis thật;
  - chốt luồng web;
  - thiết kế lại agent theo slide nghiệp vụ (`realdata/kakaka1.pdf`), triển khai và test bằng kịch bản end-to-end;
  - chỉnh văn phong và model.

## Việc đã làm

### 1. Đánh giá agent hôm trước, chạy Docker (cách A)
- Agent bản 2026-12-15:
  - không áp đặt nghề, phản chiếu chi tiết tốt;
  - nhưng không ghi việc hẹn, hay hỏi dồn, ghi chép giọng biên bản;
  - các luồng Holland, bản đồ nghề, rổ, form chưa test live.
- **Docker trong WSL:** chọn cách A, chạy cả service `app` trong compose. `GET /health` báo Mongo và Redis đều kết nối, Windows gọi được `localhost:8000`.
- **Bẫy WSL:** container chỉ sống khi còn một tiến trình `wsl`. WSL tắt giữa một lượt chat thì khóa học sinh trong Redis treo 180 giây, và lượt sau nhận lỗi sau 20 giây chờ. Khi test lâu, giữ WSL bằng `wsl -e sleep 900` chạy nền.

### 2. Chốt luồng web → [ADR 0016](../decisions/0016-luong-web-dang-nhap-test-truoc-chat.md)
- Người dùng chốt:
  - **phải đăng nhập mới dùng sản phẩm**; khách chỉ có Trang chủ (landing) và Tra cứu nghề;
  - **trắc nghiệm làm 1 lần, xong mới chat**; kết quả test được gửi cho agent mỗi lượt;
  - đăng nhập xong có 5 tab: Trang chủ, Tra cứu nghề, Trắc nghiệm, Hành trình hướng nghiệp, Trò chuyện;
  - trang admin sẽ làm lại toàn bộ.
- Tạo ở gốc Workspace:
  - **`VIEC-CAN-QUYET.md`**: phần A đã chốt, phần B luồng web mới, phần C câu hỏi còn mở;
  - **`FE-HANDOFF.md`**: luồng, header, danh sách trang, giao diện từng trang, API (mock trước, Backend chưa làm), dữ liệu mẫu, điều kiện hoàn thành. Viết cho bạn FE dựng khung trước rồi ghép sau.

### 3. Thiết kế lại agent → [ADR 0014](../decisions/0014-agent-5-buoc-o-ho-so-3-lop-prompt.md), [ADR 0015](../decisions/0015-guard-an-toan-truoc-agent.md)
- Thảo luận trong `Workspace/THIET-KE-AGENT.md`. Người dùng mô tả flow 6 điểm:
  1. câu chào cố định;
  2. chuyển bước khi học sinh đồng ý;
  3. đi theo học sinh, cuối câu luôn có câu nối về hành trình (trừ lượt nhạy cảm);
  4. hôm sau quay lại thì chào, nhắc tiến độ, hỏi có tiếp tục không;
  5. lưu biểu mẫu trên web thì agent biết;
  6. hết hành trình thì agent vẫn là người đồng hành.
- Chốt thêm:
  - bỏ giấu Holland;
  - không làm bộ hẹn giờ tự tóm tắt khi nghỉ; thay bằng tóm tắt cuốn chiếu sau mỗi lượt, chốt khi sang buổi mới;
  - xóa dữ liệu test cũ trong Mongo dev.
- Kế hoạch 12 bước được duyệt (`.claude/plans/cozy-leaping-rabbit-…md`) và **đã làm hết**:
  - `ho_so.yaml` + `ho_so.py`;
  - schema `journey.py` viết lại;
  - `progress.py`: code tính "vững", bỏ LLM chấm;
  - `session.py`: thêm luật qua ngày theo giờ VN;
  - cây prompt mới: `agent/system.md`, `welcome.md`, `steps/0…5, done`, `briefing.md`, `guard/*`, `recorder/slots*`;
  - tool: bỏ `record_holland_hypothesis` và `view_holland_result`, thêm `chuyen_buoc` và `record_decision`, bỏ cổng chặn;
  - `guard.py` (mới);
  - `recorder.py`: `apply_slots`, tự bắt việc hẹn;
  - REST: `/slots`, `/basket/{name}/form|reason`, `/decision`, `/forms/plan` theo SMART; `GET` có `welcome`, `steps`, `ho_so_labels`;
  - `cap_nhat_web`, `safety_events`.
- Prompt cũ chuyển sang `archive/companion_v1/prompts/`.
- Lỗi gặp khi làm:
  - Jinja hiểu `o.items` là phương thức của dict → đổi khóa thành `entries`;
  - Jinja không có filter `map("extract")` → đổi sang vòng for;
  - `read_journey.md` in "buổi None" với mục học sinh tự thêm → thêm điều kiện.
- Cập nhật `FE-HANDOFF.md` (4.4.1–4.4.5, 4.5, 5.2, 6.1). Sinh `FE-MOCK-JOURNEY.json` và `FE-MOCK-JOURNEY-EMPTY.json` từ `JourneyService.view`.

### 4. Kiểm thử thành phần
- `tests/unit`: **159 pass, 0 fail** (mốc cũ 135). Có thêm `test_ho_so`, `test_guard`; viết lại 9 file theo schema mới.
- Live, chạy từng file, đều pass:
  - mới: `test_live_intro`, `test_live_guard` (3 test), `test_live_web_update`;
  - viết lại: `test_live_turn`, `test_live_recorder`, `test_live_multi_session`;
  - giữ nguyên: `test_live_ws`.
- Thư ký nano chép lời mẹ nhận xét vào cả ô tính cách và hạn chế → thêm luật "mỗi ý chỉ vào một ô; lời người khác chỉ vào `nguoi_khac_nhan_xet`".
- **Smoke test Docker** (build lại image):
  - WS chỉ nhận start/token/end;
  - bước 0 → 1;
  - `welcome` thành null sau lượt đầu;
  - `cap_nhat_web` được đánh dấu đã xem;
  - đã xóa user test sau khi chạy.
- Mongo dev: đã drop `journeys` và `chat_messages`.

### 5. Hai kịch bản E2E (`tests/live/test_live_e2e_*.py`, khung `_scenario.py`)
- **Happy:** học sinh Minh (Holland Nghiệp vụ, Xã hội, Quản lý), 4 ngày, khoảng 23 lượt, đi từ bước 0 tới 6:
  - ngày 1: bước 1, câu hỏi về Holland;
  - ngày 2: tra bản đồ nghề, rổ Kế toán + Kiểm toán, biểu mẫu nghề trên web;
  - ngày 3: biểu mẫu trường, trải nghiệm, chốt quyết định qua chat;
  - ngày 4: kế hoạch SMART trên web, khép hành trình.
- **Messy:**
  - "alo", đòi nhảy thẳng bước 5, prompt injection, nhờ giải tích phân, gõ không dấu;
  - "em hợp nghề gì nói luôn", hỏi lương và điểm chuẩn;
  - bị bố mắng (nhạy cảm), "bạn có người yêu chưa";
  - sang bước 2 sớm, thêm 6 nghề có cả Youtuber, bỏ hết rổ rồi quay lại bước 1;
  - lưu web với revision cũ và với ô lạ;
  - web ghi ước mơ "họa sĩ" rồi chat nói "streamer";
  - ngắt sau token đầu, mở cuộc chat mới, nói dối đã điền biểu mẫu;
  - "không muốn sống" rồi "em đùa thôi";
  - spam 3000 ký tự, emoji, 23h rồi qua nửa đêm.
- Có tiêu chí **cứng** (trượt là fail) và tiêu chí **văn phong** (chỉ báo cáo). Báo cáo markdown ở `tests/live/reports/` (gitignore).

| Lần chạy | Kết quả | Lỗi chính |
|---|---|---|
| Happy, văn phong cũ | 22/24, hết tiêu chí cứng | Thư ký nano không điền đủ bước 1 (gộp 2 sở thích, Holland bị ghi vào Sở thích); không mời sang bước 3 khi bước 2 đã đủ |
| Messy | 36/37, hết tiêu chí cứng | Tiêu chí trượt là do bộ kiểm tra bắt nhầm chữ "nghề" trong câu "không vội bàn chuyện học hay nghề" |
| Happy, văn phong mới (mục 6) | 23/25, hết tiêu chí cứng | Thư ký bỏ sót lý do chọn Kế toán; bước 1 chưa vững vì sở thích bị gộp |

Lỗi thật trong messy mà bảng tiêu chí không bắt được:
1. Thư ký ghi "giải giúp em tích phân" thành sở thích.
2. Agent bịa lý do bị ngắt ("bị ngắt vì mình đang kéo bạn quay lại bước 1").
3. Mở chat mới trong cùng ngày mà agent nói "hôm trước".
4. Ước mơ trên web khác ước mơ trong chat, agent không hỏi lại.
5. "alo" ở bước 0: agent hỏi luôn câu của bước 1.

### 6. Văn phong và model → [ADR 0017](../decisions/0017-model-va-van-phong-agent.md)
- Người dùng nhận xét câu "Nhìn kết quả trắc nghiệm thì nhóm C của bạn khá cao…" là cụt, và học sinh không biết "C" là gì. Ý chung: câu trả lời ngắn không giữ được học sinh; muốn tăng temperature, trả lời dài hơn, có câu hỏi dẫn dắt; không cần giống buổi tư vấn thật của cô Hoa.
- Phát hiện: `temperature` chưa từng có tác dụng. `gpt-5.4-mini` với effort `low` từ chối `temperature` (lỗi 400); với effort `none` thì nhận.
- Sửa:
  - agent dùng effort `none`, temperature 0.8 (`agent_reasoning_effort` riêng; thư ký và guard giữ `low`);
  - `system.md` có văn phong 3 phần và ví dụ mới;
  - thẻ bước 1: Holland nói trong một lượt riêng, gọi nhóm bằng tên;
  - `holland_result.md` để tên nhóm đứng trước, chữ cái trong ngoặc.
- Kết quả: số từ mỗi câu trả lời (ít nhất / trung vị / nhiều nhất) từ 24/73/154 lên 97/184/372; không còn chữ cái nhóm trần. Lỗi mới:
  - agent gợi ý nghề ("rất đáng để bạn đưa vào rổ");
  - có lượt quá dài (liệt kê cả 30 nghề).
- **Model thư ký:** người dùng hỏi thư ký có phải sub-agent không. Trả lời: không. Đây là một lần gọi LLM có structured output, chạy nền do code điều phối; code mới là bên quyết định ghi. Sau đó thử 3 model trên 3 lượt mẫu, mỗi lượt 3 lần (bảng ở ADR 0017):
  - `gpt-4o-mini` (người dùng chọn thử): tách ý tốt nhưng chỉ ghi đúng ô Holland 1/3 lần;
  - chốt **`gpt-5.4-mini`**, thêm luật vào `slots.md`: hai sở thích tách 3/3, Holland đúng 3/3.
- Guard tách khóa riêng `guard_model`, vẫn dùng `gpt-5.4-nano`.

### 7. Chi phí, hiển thị trên FE
- **Giá mỗi 1M token (input / output):**
  - `gpt-5.4-mini` $0.75 / $4.50;
  - `gpt-5.4-nano` $0.20 / $1.25;
  - `gpt-4o-mini` $0.15 / $0.60.
- **Đếm token thật của prompt:**
  - instructions agent 3.5k, mô tả tool 1.1k;
  - instructions thư ký 1.2k, guard 0.3k;
  - câu trả lời trung vị 241, nhiều nhất 559.
- **Ước tính:** khoảng $0.01 (khoảng 250–300đ) mỗi lượt; khoảng $0.55–0.65 cho một học sinh đi hết hành trình (khoảng 60 lượt). Agent chiếm trên 85%.
- **Hiển thị trên FE:** cập nhật theo từng lượt chat, không phải đợi xong bước.
  - Ô do thư ký ghi: có sau `end` vài giây.
  - Rổ, bước, quyết định: có ngay khi nhận `end`.
  - Không có cơ chế đẩy: FE tự tải `GET /journey` khi mở trang. Nếu hiển thị hồ sơ ngay cạnh chat thì tải thêm một lần khoảng 5 giây sau `end`.
  - Người dùng: "kiểu gì cũng phải xử lý FE".

### 8. Tài liệu
- Viết lại README của AI-Service: README gốc (trước đó vẫn mô tả LangGraph), `app/services/companion/README.md` (mới), `app/prompts/README.md`, `tests/README.md`, `tests/performance/README.md`.
- `docs/*.md` vẫn là tài liệu của bản LangGraph cũ; README gốc đã ghi chú là không còn đúng.
- Guide:
  - viết lại [kiến trúc agent](../architecture/ai-service-companion.md);
  - ADR 0014–0017;
  - cập nhật trạng thái ADR 0007 và 0012;
  - cập nhật open-issues, bảng API trong [việc BE/FE](../backlog/2026-12-16_viec-be-fe.md), conventions;
  - cập nhật mốc test trong `Workspace/CLAUDE.md`.

## Trạng thái cuối session
- **Không commit** (chờ repo mới). Mọi thay đổi nằm trên đĩa, nhánh `p1`.
- File ở gốc Workspace: `VIEC-CAN-QUYET.md`, `FE-HANDOFF.md`, `FE-MOCK-JOURNEY.json`, `FE-MOCK-JOURNEY-EMPTY.json`, `THIET-KE-AGENT.md`.
- Docker trong WSL:
  - `chatbot_api` đang chạy image build trước phần văn phong và model;
  - muốn chạy với code mới thì `docker compose up -d --build app`.
- `.gitignore` thêm `tests/live/reports/`.
- Đã tắt dev server Frontend.

## Việc tiếp theo
1. **Văn phong:**
   - cấm gợi ý nghề ở thẻ bước 2;
   - giới hạn độ dài (khoảng 120–200 từ, liệt kê nghề tối đa 6–8 cái);
   - nếu vẫn gợi ý nghề thì thử quay về effort `low`.
2. **Lỗi từ kịch bản messy:**
   - bản tin cần báo "mở chat mới, cùng ngày" và báo lượt trước bị ngắt;
   - agent hỏi lại khi lời trong chat khác ô học sinh đã tự sửa;
   - sửa bộ kiểm tra từ khóa ở lượt buồn.
3. **Golden set** cho guard (nhãn), thư ký (ô đúng), văn phong. Đo **token và chi phí thật** trên log.
4. Chạy lại cả hai kịch bản E2E sau khi sửa.
5. Backend/Frontend theo [việc BE/FE](../backlog/2026-12-16_viec-be-fe.md) và `FE-HANDOFF.md`. Đây là phần lớn nhất trước khi học sinh thật dùng được.
6. Kiểm `gpt-5.4-nano` có bị deprecated không (guard).
