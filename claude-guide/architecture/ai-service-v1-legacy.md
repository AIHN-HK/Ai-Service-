# Kiến trúc v1 — Tư vấn 5 State (đã archive)

Code nằm ở `chatbot-service/archive/v1/`. File này tóm tắt cách v1 hoạt động để tham khảo khi xây lại.

## Ý tưởng

Bot dẫn học sinh qua 5 giai đoạn:

| State | Node | Mục tiêu |
|---|---|---|
| 1. Hiểu bản thân | `state1_explore` → `state1_holland` | Sở thích đủ "bộ 3" (sự việc, lý do, cảm xúc), góc nhìn bên ngoài, Holland test + xác nhận độ chính xác ≥ 60% |
| 2. Phân tích Holland | `s2_mapping_agent` → `s2_exploration_agent` → `s2_checkout_agent` | Holland → khối ngành, khai vấn từng nghề, chốt giỏ 2–5 ngành |
| 3. Thẩm định | `s3a_career_deepdive` → `s3b_school_alignment` | Form nghề 10 câu (≥ 1), form trường 10 câu (≥ 3) |
| 4. Trải nghiệm | `state4_agent` | Bài tập trải nghiệm, đánh giá 4 chiều, chốt ngành |
| 5. Kế hoạch | `s5a_collect_info` → `s5b_generate_plan` | Mục tiêu, nguồn lực, bảng kế hoạch |

## Cách vận hành

```
START → route_by_state → [1 trong 10 agent] ─tool_calls─► tools → route_by_state → agent …
                               └─ hết tool_call ─► process_memory → save
```

- **Trạng thái nằm ở MongoDB**, trong `profile.state_tracker.current_state` và `current_node`, không nằm trong graph. Router chỉ đọc 2 trường này.
- **10 agent node giống hệt nhau:** cùng LLM, cùng 7 tool, cùng `execute_llm_async`; chỉ khác file prompt.
- **Chuyển bước:** chỉ tool `advance_state` được đổi `current_node`/`current_state`, sau khi kiểm tra guard của bước hiện tại.
- **Mỗi lượt gọi LLM:** system prompt (profile + Holland + guardrail + long-term memory) + prompt của state, cộng với 40 tin gần nhất, profile được nối thêm vào tin nhắn cuối của user.
- **Sau mỗi lượt:** `process_memory` (embed hội thoại vào Qdrant, trích facts bằng LangMem) rồi `save_history`.

## 7 tool

| Tool | Chức năng |
|---|---|
| `update_user_profile` | Gộp JSON tự do vào profile, tự đánh dấu slot hoàn thành |
| `advance_state` | Kiểm tra guard rồi chuyển node/state |
| `get_user_profile_status` | Xem state, slot còn thiếu |
| `get_test_history` | Lịch sử bài Holland |
| `research_task` | Sub-agent tìm web qua Tavily (3 vòng + tổng hợp thành bảng) |
| `search_knowledge_base_tool` | RAG trên Qdrant + metadata Mongo |
| `search_chat_history` | Tìm hội thoại các phiên trước trên Qdrant |

## Đáng giữ lại khi làm lại
- Thiết kế quy trình 5 giai đoạn và nội dung prompt từng bước (`archive/v1/app/prompts/states/`).
- Form thẩm định nghề/trường 10 câu (`archive/v1/app/schemas/user.py`).
- Ý tưởng guard ở tầng Python thay vì để LLM tự quyết.

## Vì sao không dùng tiếp
Xem [review](../reviews/2026-11-26_v1-graph-tools-review.md). Tóm gọn: trạng thái có 3 nguồn sự thật lệch nhau, cache làm kết quả chuyển state bị cũ, ghi profile không an toàn khi tool chạy song song, LLM vượt được guard.
