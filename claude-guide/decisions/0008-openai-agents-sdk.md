# 0008 — AI-Service: dùng OpenAI Agents SDK (`openai-agents==0.20.0`) cho agent đồng hành

- **Ngày:** 2026-12-14
- **Trạng thái:** Đã chốt cho prototype; áp dụng vào `app/` khi chuyển prototype vào service.

## Bối cảnh
- Agent đồng hành ([ADR 0007](0007-agent-dong-hanh-thay-state-machine.md)) chỉ có một agent và ~8 tool, cộng vài lời gọi có output cấu trúc chạy nền. Không cần đồ thị nhiều node như LangGraph của V1.
- `app/` và `requirements.txt` hiện dùng `langchain-openai` 1.1.7 (cần `openai<3`) và FastAPI 0.128 (cần `starlette<0.51`).

## Quyết định
Dùng **OpenAI Agents SDK, ghim `openai-agents==0.20.0`**.
- Bản mới nhất 0.27 (và mọi bản từ 0.21) cần `openai>=3` và `starlette>=1.3.1`, xung đột với hai gói trên. 0.20.0 chỉ cần `openai>=2.45,<3`. Cài thử: `openai` lên 2.54, `pip check` sạch.
- Tắt tracing (`set_tracing_disabled(True)`) vì dữ liệu là của học sinh.
- Model: agent `gpt-5.4-mini` (reasoning effort low); việc nền `gpt-5.4-nano`. Đổi bằng biến môi trường `DONG_HANH_AGENT_MODEL`, `DONG_HANH_NEN_MODEL`. Model gpt-5.x là model suy luận: không đặt temperature (`cau_hinh.model_settings` tự chọn).

## Lý do
- API gọn cho đúng bài toán: `Agent(instructions=callable)` dựng instructions động mỗi lượt; `@function_tool` sinh schema từ chữ ký hàm và docstring; `Runner.run_streamed` cho token delta (`ResponseTextDeltaEvent`) để nối vào frame `token` của Backend; `output_type` Pydantic cho việc nền.
- So khớp với `gpt-4.1` ở phần mở đầu: `gpt-5.4-mini` hỏi một câu mỗi lượt, ít sáo hơn; `gpt-4.1` hỏi 3 câu một lượt.

## Hệ quả
- Muốn lên SDK ≥ 0.21 phải bỏ hoặc nâng `langchain-openai` và FastAPI/starlette trước.
- Khi bỏ LangGraph khỏi `app/`, phần checkpoint ở [ADR 0006](0006-ai-service-luu-phien-chat-bang-mongo.md) (`langgraph-checkpoint-mongodb`) không còn cần: hồ sơ và tin nhắn lưu thẳng bằng `Store` của prototype (hiện in-memory, giao diện async sẵn cho Mongo).
