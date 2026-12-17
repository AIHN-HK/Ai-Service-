# Review 2026-12-08 — Lỗ hổng luồng và nghiệp vụ của v1

Bổ sung cho [review 2026-11-26](2026-11-26_v1-graph-tools-review.md) (lỗi kỹ thuật). Review này đối chiếu v1 với [quy trình nghiệp vụ gốc](../nghiep-vu/quy-trinh-huong-nghiep.md) và với contract Backend hiện tại. Đường dẫn tính từ `chatbot-service/archive/v1/app/`.

## A. Lỗ hổng luồng (máy trạng thái)

| # | Lỗ hổng | Vị trí | Hậu quả |
|---|---|---|---|
| A1 | **Chỉ đi tới, không có đường lùi.** `STATE_TRANSITIONS` một chiều, `advance_state` chỉ tăng | `schemas/user.py:46`, `user_tools.py:557` | Prompt State 4 bảo "gợi ý quay lại GĐ2/3 xem ngành khác" (EC-3) nhưng không tool nào làm được. Fit score ≤ 5 thì bị BLOCK, không tiến, không lùi: **ngõ cụt** |
| A2 | **Guard State 2B không bao giờ đạt bằng đường hợp lệ.** `career_verified` chỉ tự bật khi `explored_careers_details` ≥ 2, nhưng **không prompt nào ghi trường này** | `user_tools.py:267`, `prompts/states/state2_explore_career.md` | Hoặc kẹt mãi ở 2B, hoặc LLM tự ghi `career_verified: true` để vượt guard. Guard vừa chặn sai vừa vô tác dụng |
| A3 | **"Chờ người dùng đi làm việc ngoài đời" chỉ là chữ trong prompt.** `awaiting_task` được khai báo 4 giá trị, code chỉ đọc ở 2 node State 1. Giá trị `experience` (State 4) không chỗ nào xử lý. LLM tự ghi `awaiting_task` qua JSON tự do | `schemas/user.py:110`, `agents/state1_self_discovery.py:52,84` | Không có khái niệm "phiên tạm dừng / quay lại sau 1–2 tuần" ở tầng code, trong khi nghiệp vụ Bước 1 (điểm thấp đều) và Bước 4 bắt buộc như vậy |
| A4 | **Holland bị xử lý 2 lần.** 3 trường hợp đặc biệt được xử lý ở State 1 (`state1_holland`) và lại ở State 2 (`s2_mapping_agent`). EC-2 ở State 2 "DỪNG NGAY" dù State 1 đã cho qua | `prompts/states/state1_holland.md`, `state2_mapping_cluster.md` | Hành vi khác nhau tùy node nào bắt được; người dùng có thể bị dừng ở State 2 sau khi đã được xác nhận ở State 1 |
| A5 | **Vòng xác nhận Holland không có lối ra.** < 60% thì "hỏi tiếp cho tới khi ≥ 60%". Guard còn cho qua nếu LLM ghi `is_confirmed: true` mà không có `accuracy_score` | `state1_holland.md:98`, `user_tools.py:417` | Người dùng không đồng ý với kết quả test sẽ kẹt mãi; hoặc LLM tự xác nhận hộ |
| A6 | **COMPLETED quay về `s5b_generate_plan`.** Không có trạng thái "đã xong, chỉ hỏi đáp/cập nhật" | `graph.py:254` | Mỗi tin nhắn sau khi hoàn thành lại chạy node sinh kế hoạch |
| A7 | **Chuyển node dựa vào việc LLM nhận ra câu "ok/sẵn sàng"** rồi tự gọi `advance_state`, và nhận dạng "người dùng vừa nộp form" bằng cách LLM tự nhìn lịch sử | Mọi prompt state | Chuyển bước không ổn định, phụ thuộc mô hình; không có xác nhận chuyển bước ở tầng code |

## B. Lệch so với nghiệp vụ gốc (PDF)

| # | Nghiệp vụ gốc | v1 làm | Hệ quả |
|---|---|---|---|
| B1 | Bước 2: Holland → **khối ngành → 26 nhóm ngành A–Z** → nghề | Bỏ tầng 26 nhóm. Từ khối ngành, người dùng tự nêu tên nghề; LLM tự "soi" | Không có dữ liệu tra cứu; gợi ý nghề phụ thuộc trí nhớ LLM. Nghề được nạp giỏ không bị kiểm có thuộc khối đã chọn không |
| B2 | Tên khối ngành: C → **Vận hành kinh doanh**, E → Quản trị & Bán hàng, A → Nghệ thuật | Prompt đặt tên khác: C → "Dữ liệu & Hành chính", E → "Quản trị & Kinh doanh", A → "Nghệ thuật & Sáng tạo" | Lệch thuật ngữ với tài liệu và với bản đồ ACT |
| B3 | Bước 2.2: **mỗi nghề trong giỏ** một biểu mẫu nghề | Guard chỉ cần **≥ 1** form nghề | Giỏ 3 nghề nhưng chỉ thẩm định 1 vẫn qua |
| B4 | Bước 3: **mỗi nghề** một biểu mẫu trường (≤ 5 trường) | Guard cần **≥ 3 trường tổng cộng**, form trường **không gắn với nghề nào** | Không biết trường nào cho nghề nào; 3 trường cho 1 nghề vẫn qua |
| B5 | Bước 4: trải nghiệm **từng nghề đã chọn**, mỗi nghề một biểu mẫu, đọc lại cả hành trình rồi quyết | `state4_data` chỉ có **một** bộ trường cho **một** trải nghiệm | Không so sánh được giữa các nghề; quyết định dựa trên 1 trải nghiệm |
| B6 | Bước 5: kế hoạch theo **năm học (tháng 8 → 7)**, câu cam kết "sẽ trở thành SV ngành … trường …", nguồn lực **cá nhân/gia đình/nhà trường** | Thu "ước mơ tuổi 35–40", "mục tiêu 2 năm", `action_items`/`support_resources` dạng chuỗi tự do | Kế hoạch không theo khung của tài liệu; không có cấu trúc để hiển thị dạng bảng |
| B7 | Bước 1: 5 cách hiểu bản thân, trắc nghiệm chỉ là khai mở | Bắt buộc "≥ 2 sở thích đủ bộ 3 (sự việc, lý do, cảm xúc)" + `considering_careers` + góc nhìn ngoài. Cách 4 (học tập) và cách 5 (trải nghiệm hoạt động) không được theo dõi | Quy tắc "bộ 3" và "ngành đang cân nhắc" không có trong PDF (có thể từ phương pháp riêng của chuyên gia, cần xác nhận). Hai cách hiểu bản thân bị bỏ |
| B8 | 3 đối tượng: học sinh, cha mẹ con lớp 9–12, cha mẹ con nhỏ | Chỉ học sinh | Cần chốt phạm vi |

## C. Lệch với hệ thống hiện tại (Backend)

| # | Lỗ hổng | Hậu quả |
|---|---|---|
| C1 | Hồ sơ và tiến trình v1 lưu ở Mongo **theo `user_id`**, mọi user tool nhận `user_id` từ LLM. **Backend hiện không gửi `user_id`** | Nếu bật lại v1 với Backend hiện tại: không có khóa để lưu hồ sơ, LLM sẽ bịa `user_id` hoặc tool lỗi |
| C2 | Điểm Holland lấy từ 3 nguồn: `test_json` client gửi, `get_test_history` (Mongo của AI-Service), hoặc **hỏi người dùng tự gõ điểm**. Backend lưu bài Holland ở **PostgreSQL**, không ghi vào Mongo của AI | `get_test_history` gần như luôn rỗng; LLM sẽ bảo người dùng gõ điểm, không kiểm chứng được |
| C3 | Client gửi `profile_json` thì DB bị bỏ qua (review cũ #3) | Hai nơi giữ hồ sơ, lệch nhau |
| C4 | Tool phát frame `tool_start`; Backend coi là lỗi giao thức | Mọi lượt có gọi tool sẽ hỏng |

## D. Công nghệ v1 đã dùng

| Lớp | Công nghệ | Dùng để | Ghi chú |
|---|---|---|---|
| API | FastAPI, uvicorn, WebSocket | REST `/api/v1/chat`, WS `/ws/chat/{thread_id}` | Vẫn giữ ở core |
| Orchestration | **LangGraph** `StateGraph` (10 agent node + `tools` + `process_memory` + `save`), `astream_events` v2 | Máy trạng thái 5 State | State thật nằm ở Mongo, không trong graph |
| LLM | `langchain-openai` `ChatOpenAI` **gpt-4o-mini**, temperature 0.2, `bind_tools` | Mọi node dùng chung 1 LLM + 7 tool | |
| Tool | `@tool` LangChain, `SafeToolNode` tự viết | 4 user tool + research + RAG + tìm lịch sử | Cache kết quả tool trong Redis |
| Checkpoint | `langgraph-checkpoint-redis` `AsyncRedisSaver` | Lưu messages theo `thread_id` | Vẫn giữ ở core |
| Hồ sơ | **MongoDB** (motor) | Profile, state_tracker, lịch sử test, `chat_history` | |
| Cache | Redis + **redisvl `SemanticCache`** (HNSW, OpenAI embedding) | Cache câu trả lời theo độ giống ngữ nghĩa, cache tool/search/embedding | Gốc của lỗi "advance_state bị cache" |
| RAG | **Qdrant** + metadata Mongo (dữ liệu từ ETL-Service) | `search_knowledge_base_tool` | Qdrant tự host ban đầu trống |
| Trí nhớ dài hạn | **LangMem 0.0.30** + Qdrant | Trích facts, embed hội thoại cũ, `search_chat_history` | |
| Web research | **Tavily** + sub-agent tự viết (3 vòng + tổng hợp) | `research_task` | Thiếu key vẫn chạy và bịa số liệu |
| Hạ tầng | Redis (rate limit, circuit breaker, pub/sub hủy), structlog, tenacity, Docker Compose | | Vẫn giữ ở core |

## Kết luận cho thiết kế lại

1. Quy trình nghiệp vụ cần được mô hình hóa **cả chiều lùi và trạng thái chờ** (người dùng đi làm việc ngoài đời rồi quay lại), không chỉ 5 bước tuần tự.
2. Dữ liệu nên gắn theo **từng nghề trong giỏ**: form nghề, form trường, trải nghiệm đều là 1-n theo nghề.
3. Bảng Holland → khối → 26 nhóm → nghề phải là **dữ liệu tra cứu**, không để LLM tự nhớ; đối chiếu với danh mục O\*NET của Backend.
4. Định danh người dùng và nguồn điểm Holland phải chốt theo những gì Backend thực sự gửi (`sessionId`, `profile_json`, `test_json`).
