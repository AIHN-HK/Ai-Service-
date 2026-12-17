# Tests

```
tests/
├── unit/                 không cần server, DB hay mạng: LLM giả, Mongo/Redis trong RAM
│   └── companion_fakes.py   journey mẫu (fill_step, add_slot), streamer/runner giả
├── live/                 gọi OpenAI thật. Chỉ chạy khi RUN_LIVE=1, mỗi lần MỘT file (tốn tiền)
│   ├── _common.py           build() ráp CompanionService thật trên kho RAM; show/show_profile
│   ├── _scenario.py         khung kịch bản E2E: ngày, lượt, lưu web, check, báo cáo markdown + số đo
│   ├── _metrics.py          token theo vai trò, độ trễ, chi phí (bảng giá model, Tavily)
│   └── reports/             báo cáo E2E sinh ra (gitignore)
├── performance/          Locust của bản LangGraph cũ (số liệu báo cáo), chưa sửa theo contract mới
└── test_ws_chat.py       client WS thủ công của bản cũ: gửi frame không có sessionId, chờ `cancelled`
                          → KHÔNG còn đúng contract, dùng tests/live/test_live_ws.py thay thế
```

## Chạy

```bash
# Windows: đặt PYTHONIOENCODING=utf-8 và dùng .venv/Scripts/python.exe
python -m pytest tests/unit -q                                      # mốc 2026-12-16: 171 pass, 0 fail
RUN_LIVE=1 python -m pytest tests/live/test_live_turn.py -q -s      # một file live
```

Một thay đổi không được làm giảm số unit test pass.

## Unit (`tests/unit/`)

| Phần | File |
|---|---|
| Agent đồng hành | `test_companion_service` (một lượt: guard, câu chào, lưu, ngắt giữa chừng), `test_lookup_tools`, `test_guard`, `test_briefing`, `test_companion_tools`, `test_recorder`, `test_session`, `test_progress`, `test_ho_so`, `test_prompts` |
| Dữ liệu | `test_journey_schema`, `test_repositories`, `test_student_lock`, `test_holland`, `test_career_map` |
| API | `test_ws_contract` (contract 4 frame với Backend), `test_journey_api` (REST hành trình, 409/422/423), `test_api` |
| Hạ tầng | `test_config`, `test_middleware`, `test_schemas`, `test_utils` |

## Live (`tests/live/`, `RUN_LIVE=1`)

Mỗi file kiểm một phần. Tất cả đều in hội thoại ra để người đọc tự chấm văn phong.

| File | Kiểm gì |
|---|---|
| `test_live_turn.py` | Lượt đầu ở bước 0: stream, lưu, cuối câu hỏi "sẵn sàng chưa" |
| `test_live_intro.py` | Bước 0 → đồng ý → `chuyen_buoc` sang bước 1 |
| `test_live_recorder.py` | Thư ký điền ô có trích dẫn thật, bắt việc hẹn, viết tóm tắt |
| `test_live_multi_session.py` | Hôm sau quay lại: chào, nhắc tiến độ, hỏi thăm việc hẹn |
| `test_live_guard.py` | Nhãn guard cho tin bình thường, buồn, nguy hiểm (câu cố định 111/115) |
| `test_live_web_update.py` | Lưu biểu mẫu trên web → lượt sau agent nhắc tới |
| `test_live_lookup.py` | Backend Tavily/Qdrant (skip nếu thiếu key hoặc chưa có dữ liệu); agent không tra khi học sinh kể chuyện, có tra khi hỏi về nghề; hỏi điểm chuẩn thì gọi `search_web`, không có nguồn thì không nói số |
| `test_live_ws.py` | Uvicorn trong tiến trình test, client đóng vai Backend: chỉ nhận start/token/end |
| `test_live_e2e_happy.py` | **Kịch bản trọn hành trình**: học sinh Minh, 4 ngày, khoảng 23 lượt, bước 0 → 6, có lưu biểu mẫu trên web. Mất khoảng 4 phút |
| `test_live_personas.py` | **3 persona** có kết quả Holland riêng: Lan (Nghệ thuật - Xã hội, nói kiểu teen, bước 0→3), Hùng (Kỹ thuật, trả lời cụt, quay lại sau 3 ngày), Mai (cả 6 nhóm thấp, chuyện nhạy cảm). Đo token, độ trễ, chi phí từng lượt. Chạy từng nhân vật: `-k lan` / `-k hung` / `-k mai` |
| `test_live_e2e_messy.py` | **Kịch bản phá**: nhảy bước, prompt injection, nhờ làm bài, hỏi lương, buồn, nguy hiểm rồi nói đùa, spam, emoji, ngắt giữa chừng, revision cũ, qua nửa đêm… Mất khoảng 3 phút |

Hai kịch bản E2E chia tiêu chí làm hai loại:
- **cứng:** trượt là test fail;
- **văn phong:** chỉ ghi vào báo cáo.

Báo cáo nằm ở `tests/live/reports/e2e_happy.md` và `e2e_messy.md`, gồm hội thoại, tool đã gọi, những gì thư ký đã ghi, hồ sơ cuối và bảng tiêu chí. Muốn viết kịch bản mới thì dùng `Scenario` trong `_scenario.py`: `sc.day()`, `sc.say()`, `sc.web_save()`, `sc.check()`, `sc.report()`. `Scenario(..., test_json=…)` đặt kết quả Holland riêng; mỗi lượt tự ghi số đo, báo cáo có mục "Đo lường" và file `.json` cùng tên (persona: `persona_<tên>.md|.json`).

Kết quả 2026-12-16:
- **happy:** 23/25 tiêu chí, hết tiêu chí cứng;
- **messy:** 36/37 tiêu chí; tiêu chí trượt là do bộ kiểm tra bắt từ khóa nhầm.

## Code cũ

Test của bản 5 State v1, LangGraph, prototype `dong_hanh` và `test_ws_cancellation.py` nằm ở `archive/` (không vào git).
