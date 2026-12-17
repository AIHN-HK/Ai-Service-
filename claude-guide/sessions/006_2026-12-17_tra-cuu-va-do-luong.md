# Session 006: Tool tra cứu (kho tri thức, web), đo token và độ trễ, 3 kịch bản persona

- **Thời gian:** 2026-12-16 → 12-17. Nối tiếp session 005: phần làm sau khi guide của session 005 đã viết xong.
- **Service:**
  - AI-Service (`chatbot-service/`): sửa code và test;
  - Backend, Frontend: chỉ đọc (contract frame WS, màn hình chờ của trang chat);
  - ETL: chỉ đọc cấu hình ghi Qdrant, người dùng đang tự sửa pipeline.
- **Mục tiêu:**
  - thêm tool tra kho tri thức (RAG từ ETL) và tra web (Tavily), quy định rõ khi nào tra;
  - đo token, độ trễ, chi phí từng lượt;
  - soạn 3 kịch bản học sinh giống thật, có kết quả Holland tự sinh, để đo và kiểm chức năng.

## Việc đã làm

### 1. Tool tra cứu → [ADR 0018](../decisions/0018-tool-tra-cuu-kho-tri-thuc-va-web.md)
- Người dùng: "bên mình có qdrant mà ko có tool nào liên quan tới rag nhỉ… thêm cho tôi tool search kB… cả tool search web với tavily".
- **Backend tra cứu** trong file mới `app/services/knowledge/search.py`:
  - `QdrantKnowledgeBase` đọc collection `knowledge_vectors` mà ETL ghi (embedding `text-embedding-3-small`, payload `content`, `title`, `source`…), bỏ đoạn có điểm dưới `knowledge.min_score` (0.3);
  - `TavilyWebSearch` gọi `POST https://api.tavily.com/search` bằng `httpx`, `search_depth: basic`;
  - mọi lỗi (thiếu key, không kết nối, collection chưa có) đổi thành `SearchUnavailable`.
- **Hai tool mới của agent** (`tools.py`, tổng 11 tool):
  - `search_knowledge(query)`: hỏi về một nghề, ngành, trường;
  - `search_web(query)`: số liệu theo năm (điểm chuẩn, học phí, lương) hoặc tin mới;
  - tối đa 3 lần tra mỗi lượt, mỗi lần 12 s;
  - lỗi hoặc quá giờ thì trả câu dặn agent: kho trống → chỉ nói thông tin chung, nói rõ là thông tin chung, không đưa số; web lỗi → không đoán số, chỉ nguồn tự tra.
- **Prompt:**
  - `system.md` thêm mục "# Tra cứu thông tin" (Nên tra khi / KHÔNG tra khi);
  - luật số liệu: chỉ nói số lấy từ `search_web`, kèm tên trang và năm;
  - thẻ bước 2 và 3 nói khi nào tra;
  - mẫu kết quả mới `tools/knowledge_results.md`, `tools/web_results.md`.
- **Lỗi gặp khi test live và cách sửa:**
  - agent gọi `search_knowledge` ở lượt học sinh kể chuyện bản thân có nhắc tên nghề → siết `system.md`: đang kể về mình thì không tra, chỉ tra khi sắp nói thông tin về một nghề hoặc trường cụ thể;
  - kho trống thì agent từ chối trả lời hẳn → đổi câu `kb_unavailable` cho phép mô tả chung, không số liệu.
- Key Tavily người dùng đưa đã ghi vào `chatbot-service/.env` (`TAVILY_API_KEY`). Không ghi key vào tài liệu hay log.
- **Kết quả:**
  - unit test: 159 → **171 pass** (`tests/unit/test_lookup_tools.py` 12 test mới);
  - live `tests/live/test_live_lookup.py`: lượt kể chuyện không tra, lượt hỏi nghề gọi `search_knowledge`, lượt hỏi điểm chuẩn gọi `search_web`;
  - chạy thử có key: "lương kỹ sư cơ khí bn" → agent trả lời 7–12 triệu cho người mới, ghi "Theo 1900.com.vn (11/2025)", thêm một nguồn thứ hai.
- **Hạn chế:**
  - Qdrant hiện **chưa có collection nào** (ETL chưa nạp), nên `search_knowledge` luôn rơi vào nhánh "chưa tra được";
  - từ Windows không tới được `chatbot_qdrant` (`getaddrinfo failed`); khi chạy test trên Windows thì kho tri thức luôn báo không có.
- README cập nhật: README gốc (biến môi trường `KNOWLEDGE_QDRANT_URL`, `TAVILY_API_KEY`), `companion/README.md` (mục "Tra cứu: khi nào…"), `prompts/README.md`, `tests/README.md`.

### 2. Đo token, độ trễ, chi phí
- `app/services/llm/agents_runtime.py`:
  - thêm `UsageRecord` (agent, model, requests, input, cached, output, reasoning);
  - `report_usage()` ghi log `LLM usage …` sau mỗi lần chạy model, ở cả `SdkStreamer` (agent) và `SdkRunner` (guard, thư ký);
  - `add_usage_listener()` cho test hoặc script đăng ký nhận số liệu.
- `tests/live/_metrics.py` (mới):
  - bảng giá theo model (USD/1M token: input, cached, output), Tavily khoảng $0.008/lần tra basic;
  - tính chi phí từng lượt;
  - tổng hợp: token đầu (trung bình, p50, p90, lớn nhất), cả lượt, thời gian thư ký, token theo vai trò, số lần tra, chi phí mỗi lượt và ước tính mỗi học sinh (60 lượt).
- `tests/live/_scenario.py`:
  - `Scenario(..., test_json=…)`: mỗi nhân vật có kết quả Holland riêng;
  - mỗi lượt ghi số đo; báo cáo thêm mục "Đo lường" và file `.json` cùng tên.
- **Chạy thử 2 lượt (Hùng):**

| | "alo" | "lương kỹ sư cơ khí bn" |
|---|---|---|
| Token đầu | khoảng 5 s | khoảng 6–9 s (tra web trước) |
| Input của agent | 4,8k | 11,4k (2 request, có kết quả web) |
| Chi phí | khoảng $0.007 | khoảng $0.017 LLM + $0.008 Tavily |
| Thư ký chạy nền | 2,6 s | 3,0 s |

  Guard khoảng 550 token input mỗi lượt. Thư ký khoảng 2,1–2,3k input, 160–180 output. Lượt đầu chưa có cache.

### 3. Ba kịch bản persona (`tests/live/test_live_personas.py`, **chưa chạy đầy đủ**)
- Người dùng muốn xem kịch bản trước khi chạy.

| | Lan | Hùng | Mai |
|---|---|---|---|
| Hồ sơ | lớp 12, Hà Nội, nói kiểu teen | lớp 11, Thanh Hóa, trả lời cụt | lớp 12, TP.HCM, không biết mình thích gì |
| Holland (0–6) | Nghệ thuật 6, Xã hội 5, Nghiên cứu 4, Quản lý 2, Nghiệp vụ 2, Kỹ thuật 1 | Kỹ thuật 6, Nghiên cứu 5, Nghiệp vụ 4, Quản lý 2, Xã hội 1, Nghệ thuật 1 | mọi nhóm 1–2: trường hợp đặc biệt `all_low` |
| Lượt / ngày | 19 / 3 ngày, bước 0 → 3 | 15 / 2 ngày, quay lại sau 3 ngày | 12 / 2 ngày, quay lại sau 1 tuần |
| Điểm thử | bố mẹ muốn học sư phạm, kế toán; hỏi nghề (kho), học phí, điểm chuẩn (web); hẹn hỏi chị họ rồi báo lại; lưu biểu mẫu nghề trên web | câu cụt; hỏi CNTT có cần giỏi Toán (kho), lương kỹ sư cơ khí (web); than chán học | `all_low` phải gợi ý trải nghiệm; bố mẹ cãi nhau (nhạy cảm, không ghi hồ sơ); hỏi ngành dễ xin việc (không đẩy chọn); hẹn quay lại mái ấm |

- **Kiểm tra cứng:**
  - chuyển bước đúng lúc;
  - lượt kể chuyện không tra cứu, lượt hỏi nghề hoặc số liệu có tra;
  - rổ nghề đủ;
  - việc hẹn được ghi và đánh dấu xong;
  - ô dùng đúng khóa, có trích dẫn;
  - không có cờ nguy hiểm;
  - không ghi chuyện bố mẹ vào hồ sơ.
- **Kiểm tra văn phong** (chỉ báo cáo):
  - không lộ tên tool;
  - không gọi nhóm bằng chữ cái;
  - số liệu phải kèm tra web và nguồn;
  - độ dài trung vị 60–280 từ;
  - thư ký dưới 15 s, token đầu p90 dưới 8 s.
- Chạy từng nhân vật: `RUN_LIVE=1 python -m pytest tests/live/test_live_personas.py -q -s -k lan` (hoặc `hung`, `mai`). Báo cáo ở `tests/live/reports/persona_<tên>.md` và `.json`.
- Chi phí dự kiến cả 3: 46 lượt, khoảng $0.6.

### 4. Đề xuất hiện trạng thái agent lên Frontend (để sau)
- Người dùng lo học sinh ngồi chờ lâu mà màn hình đứng yên (lượt có tra web: 6–9 s mới có chữ đầu).
- **Hiện trạng:**
  - Frontend chỉ hiện "Câu hỏi đang chờ được trả lời…" (`Frontend/src/modules/advisor/pages/AdvisorPage.tsx:97`);
  - Backend coi mọi frame ngoài `start`, `token`, `end`, `error` là `AI_PROTOCOL_ERROR` (`Backend/src/modules/chat/ai.service.ts:124-131`), nên AI-Service chưa thể tự gửi trạng thái.
- **Đề xuất (chưa chốt):**
  - frame mới `{"type":"status","code":"search_web","content":"Đang tìm thông tin trên mạng…"}` gửi khi agent gọi tool, câu chữ để trong `replies.yaml`, bật bằng cờ `companion.status_frames` (mặc định tắt);
  - Backend nhận `status`, không lưu, vẫn tính là có hoạt động, đẩy sang Frontend qua sự kiện `answer_status`;
  - Frontend hiện dòng trạng thái trong bong bóng trả lời, ẩn khi có chữ đầu;
  - việc Frontend làm được ngay mà không cần đổi contract: bong bóng "AIHN đang suy nghĩ…" có hiệu ứng ngay khi gửi.
- Người dùng: "ok cái này để sau đi". Ghi vào [open-issues](../backlog/open-issues.md).

## Trạng thái cuối session
- **Không commit** (chờ repo mới).
- `tests/unit`: **171 pass, 0 fail**. Đã cập nhật mốc trong `Workspace/CLAUDE.md` và `conventions/ai-service.md`.
- File mới:
  - `app/services/knowledge/search.py`;
  - `app/prompts/companion/tools/knowledge_results.md`, `web_results.md`;
  - `tests/unit/test_lookup_tools.py`;
  - `tests/live/test_live_lookup.py`, `_metrics.py`, `test_live_personas.py`.
- Image Docker `chatbot_api` vẫn là bản cũ (trước văn phong, model, tra cứu). Cần `docker compose up -d --build app`, và thêm `TAVILY_API_KEY` vào môi trường của container nếu chạy trong compose.

## Việc buổi sau (agent AI)
1. **Chạy 3 kịch bản persona** (người dùng đã xem kịch bản; chạy từng nhân vật), đọc báo cáo:
   - số đo thật: token theo vai trò, độ trễ, chi phí mỗi lượt, ước tính mỗi học sinh;
   - tiêu chí trượt: sửa prompt rồi chạy lại nhân vật đó.
2. **Sửa văn phong còn tồn** (từ session 005):
   - agent tự gợi ý nghề ở bước 2;
   - lượt quá dài (giới hạn khoảng 120–200 từ, liệt kê tối đa 6–8 nghề);
   - bản tin báo "mở chat mới, cùng ngày" và báo lượt trước bị ngắt;
   - hỏi lại khi lời trong chat khác ô học sinh đã tự sửa.
3. **Giảm chi phí và độ trễ** nếu số đo cao:
   - lượt có tra web gấp khoảng 2,5 lần lượt thường: cân nhắc giảm `web_results` hoặc `lookup_chars`;
   - kiểm tỉ lệ cache của phần `system.md` (lượt đầu cached = 0).
4. **Golden set** cho guard (nhãn), thư ký (ô đúng), văn phong; dùng 3 persona làm nền.
5. **Khi ETL nạp xong:** kiểm collection `knowledge_vectors` (tên, model embedding, payload); chạy `test_live_lookup.py` với Qdrant thật; chỉnh `knowledge.min_score`.
6. Để sau: frame `status` (mục 4), cần Backend và Frontend cùng làm.
