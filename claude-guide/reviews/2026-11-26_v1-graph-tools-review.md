# Review 2026-11-26 — graph.py và các tool của v1

Phạm vi: `app/core/graph.py`, `app/core/agents/`, `app/core/features/*`, `app/utils/safe_tool_node.py`, `app/core/cache.py`, `app/services/chat_service.py`. Code hiện nằm trong `archive/v1/`, nên các đường dẫn bên dưới tính từ `archive/v1/`. Số dòng ứng với commit `8a910d7`.

## 🔴 Nghiêm trọng

| # | Lỗi | Vị trí | Hậu quả |
|---|---|---|---|
| 1 | `advance_state`, `get_user_profile_status`, `get_test_history` **bị cache Redis 1 giờ**, kể cả kết quả "❌ BLOCKED". Quy tắc cache chỉ loại tool có tiền tố `update_`/`create_`…; chỉ kết quả bắt đầu bằng "Lỗi" mới không được lưu | `app/core/cache.py:251`, `app/utils/safe_tool_node.py:90` | Người dùng kẹt ở một bước tới 1 giờ, hoặc LLM tưởng đã chuyển bước trong khi DB không đổi |
| 2 | Tool ghi MongoDB nhưng **không cập nhật `profile_data` trong graph**. Sau `tools`, `route_by_state` dùng state cũ | `app/core/graph.py:431` | Quay lại node cũ với prompt cũ; gọi `advance_state` lần 2 thì nhảy thêm một bước |
| 3 | Nếu client gửi `profile_json` thì **DB bị bỏ qua hoàn toàn** | `app/services/chat_service.py:71` | Router không bao giờ thấy state mới |
| 4 | User mới có `missing_critical_slots = []` vì không khởi tạo từ `STATE_REQUIRED_SLOTS` | `app/core/features/user_tools.py:238-240, 337` | Tool báo "Đã đủ thông tin" ngay lần lưu đầu, bot rủ chuyển bước quá sớm |
| 5 | Tool chạy **song song** cùng read-modify-write cả document | `user_tools.py` (cả `update_user_profile` lẫn `advance_state`) | Mất cập nhật, chuyển state bị hoàn tác hoặc nhảy 2 bước |
| 6 | `deep_merge` chỉ thêm vào list | `user_tools.py:175-188` | Không bớt được ngành khỏi giỏ (kẹt khi > 5); sở thích hay form bị trùng làm điều kiện đếm sai |
| 7 | LLM tự ghi được `state_tracker`, `holland_confirmation.is_confirmed`, `career_verified`, `summary_plan_generated` | `update_user_profile`, `app/prompts/states/state1_holland.md:84` | Guard của `advance_state` vô tác dụng |
| 8 | `user_id` là tham số do LLM điền | Cả 5 tool có `user_id` | Đọc hoặc ghi dữ liệu của user khác |
| 9 | LLM ghi sai kiểu (`strengths` dạng chuỗi, `age: "16 tuổi"`, `basic_info` thiếu `full_name`, sở thích là chuỗi) | `chat_service.py:73-76` | Lỗi validate bị nuốt, `profile=None`, người dùng bị đẩy về State 1 mà không ai biết |

## 🟠 Lỗi logic trong từng tool

- `update_user_profile`
  - Trả "REJECTED" **trước khi lưu** nên mất mọi cập nhật khác trong cùng lần gọi (`:205-213`).
  - `specific_event` tự lấy bằng `name`, nên "bộ 3" thực tế chỉ kiểm 2 trường (`:148-150`).
  - `experience_reflection` bị chuyển vào `career_orientation`, trong khi guard State 4 đọc `state4_data` (`:121-124`).
  - `considering_careers` chỉ kiểm tra khóa có tồn tại, `null` cũng được tính là xong (`:242`).
  - `"SKIP_HOBBIES" in None` gây TypeError (`:249`).
  - `turn_count_in_state` đếm theo số lần gọi tool, không theo lượt chat.
- `advance_state`: không kiểm tra `missing_critical_slots` (ví dụ thiếu `external_feedback` vẫn qua State 1). Nếu `current_node` mang giá trị lạ thì rơi thẳng xuống đoạn chuyển State.
- `research_task`: `.env` không có `TAVILY_API_KEY`, nên tool tốn tới 4 lần gọi LLM rồi trả **bảng số liệu bịa**. Lượt ép tìm kiếm ở vòng 0 cũng tiêu mất 1 vòng.
- `search_knowledge_base_tool`: Qdrant tự host ban đầu trống; kết quả bị cache 2 lớp; `create_task` không giữ tham chiếu đến task.
- `search_chat_history`: `cacheable=True` nên không thấy lịch sử mới trong 1 giờ.
- `SafeToolNode`: chỉ một lời gọi chưa có cache là chạy lại tất cả.

## 🟡 Lỗi trong graph.py và luồng

- Không giới hạn số vòng agent ↔ tools. `MAX_TOOL_CALLS_PER_TURN` có khai báo nhưng không dùng, nên dễ chạm `GraphRecursionError`.
- `save_history` ghi `messages=[]` ở mỗi lượt. ThreadRecovery có điều kiện luôn đúng; nếu sửa một bên mà không sửa bên kia thì lịch sử bị nhân đôi.
- Lần gọi LLM sau khi chạy tool thiếu USER_ID và long-term memory.
- Profile bị đưa vào prompt 2 lần (system prompt + tin nhắn cuối), tốn token.
- `session_summary` không có trong `ChatState`.
- `should_summarize` dùng điều kiện chia hết nên hiếm khi chạy. `process_memory` chặn tín hiệu `<eos>`.
- COMPLETED dẫn về `s5b_generate_plan`, nên sinh lại kế hoạch mỗi lượt.
- Code chết `graph.py:44-245` (template thiếu biến, gọi sẽ gặp KeyError). Node `save` không có cạnh tới `END`.

## Docker / compose

- Image chứa cả gói dev (`pytest`, `locust`, `pandas`).
- `langgraph>=0.2.0` và `qdrant:latest` không ghim phiên bản.
- Qdrant không có healthcheck; `/health` luôn trả "healthy".
- Compose đặt `APP_ENV=dev` (CORS `*`). Mật khẩu Mongo mặc định là `rootpassword`.
