# AI-Service: agent đồng hành trong `app/`

Cập nhật: 2026-12-16, sau khi thiết kế lại ([session 005](../sessions/005_2026-12-16_thiet-ke-lai-agent.md)). Đây là kiến trúc đang chạy. Bản trước dùng ghi chép tự do, LLM chấm tiến độ và cổng Holland; bản đó đã được thay toàn bộ.

Quyết định liên quan:
- [0012](../decisions/0012-hanh-trinh-luu-o-ai-service.md): lưu trữ, REST;
- [0014](../decisions/0014-agent-5-buoc-o-ho-so-3-lop-prompt.md): 5 bước, ô hồ sơ, 3 lớp prompt;
- [0015](../decisions/0015-guard-an-toan-truoc-agent.md): guard;
- [0017](../decisions/0017-model-va-van-phong-agent.md): model và văn phong.

Bản thiết kế gốc (có lý do từng lựa chọn): `Workspace/THIET-KE-AGENT.md`. README trong code: `app/services/companion/README.md`, `app/prompts/README.md`.

## Bản vẽ

```
                Backend (NestJS)
                 │  WS /ws/chat/{sessionId}   frame {sessionId, message, profile_json, test_json, history, [user_id]}
                 │  REST /api/v1/journey/...  (header X-Internal-Key)
┌────────────────▼───────────────────────────────────────────────────────────────┐
│ app/api                                                                         │
│  v1/chat/websocket.py  1 lượt/kết nối: start → token… → end | error            │
│                        đóng socket = hủy lượt; token rỗng giữ kết nối mỗi 10 s  │
│  v1/journey/routes.py  xem hồ sơ · sửa ô bước 1 · rổ + biểu mẫu nghề ·          │
│                        form trường/trải nghiệm/kế hoạch · quyết định · việc hẹn │
│  deps.py               ráp service (Mongo nếu kết nối được, không thì RAM)     │
└───────┬──────────────────────────────────────────┬─────────────────────────────┘
┌───────▼────────────── app/services ──────────────▼─────────────────────────────┐
│ companion/companion_service.py  điều phối một lượt                              │
│ companion/guard.py      ① gắn nhãn an toàn (gpt-5.4-nano)                       │
│ companion/briefing.py   ② instructions = system + thẻ bước + bản tin           │
│ companion/tools.py      11 tool (chuyen_buoc, rổ, bản đồ, quyết định, tra cứu) │
│ companion/recorder.py   ③ thư ký chạy nền: điền ô, việc hẹn, tóm tắt, nén      │
│ companion/progress.py   tiến độ "vững" tính bằng code                          │
│ companion/session.py    buổi mới: lần đầu / qua ngày VN / nghỉ ≥3 giờ / chat mới│
│ companion/ho_so.py      đọc ho_so.yaml                                         │
│ journey_service.py      sửa từ web, ghi cap_nhat_web                           │
│ knowledge/holland.py · knowledge/career_map.py   dữ liệu tĩnh                  │
│ knowledge/search.py     Qdrant (kho ETL) · Tavily (web)                        │
│ llm/agents_runtime.py   Agents SDK: streamer, structured runner, ModelSettings │
└───────┬───────────────────────────┬────────────────────────────┬───────────────┘
  app/prompts/companion/       app/database                  app/utils
  ho_so.yaml + Jinja2/YAML     journey_repository ─▶ Mongo `journeys`
                               message_repository ─▶ Mongo `chat_messages`
                               redis_client       ─▶ Redis: khóa, rate limit, hủy
```

## Một lượt chat

```
WS nhận frame ─▶ student_key = "user-{user_id}" | "session-{sessionId}" ─▶ rate limit · circuit breaker ─▶ start
  ─▶ CompanionService.stream_turn:
       khóa học sinh (Redis, chờ ≤20 s) → đọc/tạo Journey → cập nhật test_json
       → session.detect_session (đóng buổi cũ: chốt tóm tắt)
       ① GUARD: nguy_hiem → stream crisis_reply, ghi safety_events (không lưu nguyên văn), DỪNG
                nhay_cam  → bản tin báo "lượt nhạy cảm: ở lại với bạn ấy, không nối về hành trình"
                lỗi/quá 4 s → coi như binh_thuong (system.md vẫn có hướng dẫn xử lý nguy hiểm)
       ② AGENT: instructions = system.md + steps/<current_step>.md + briefing.md
                buổi 1: chèn welcome.md làm tin assistant đầu tiên
                stream token; tool có thể đổi current_step, rổ nghề, quyết định, việc hẹn
       lưu 2 tin nhắn + Journey (revision CAS), đánh dấu cap_nhat_web đã xem → nhả khóa
  ─▶ end (chỉ khi đã có token có chữ) ─▶ đóng
  ─▶ ③ THƯ KÝ chạy nền: LLM đề xuất SlotsOut → apply_slots (luật cứng) → lưu
  ngắt giữa chừng → hủy, không lưu gì của lượt dở
```

**Hệ quả với Frontend:** rổ nghề, bước, quyết định và việc hẹn do agent ghi đã có ngay khi nhận `end`. Các ô do thư ký ghi thì có sau vài giây. FE nên tải lại `GET /journey` khi mở trang Hành trình. Nếu hiển thị hồ sơ ngay cạnh khung chat thì tải lại thêm một lần, khoảng 5 giây sau `end`.

## Ba lớp prompt

| Lớp | File | Đổi khi nào |
|---|---|---|
| 1. Cố định | `agent/system.md` | Không đổi giữa các lượt, nên được cache |
| 2. Thẻ bước | `agent/steps/{0_gioi_thieu … 5_ke_hoach, done}.md` | Theo `current_step` |
| 3. Bản tin | `agent/briefing.md` (`briefing.py` chuẩn bị dữ liệu) | Mỗi lượt |

Bản tin gồm:
- buổi thứ mấy và kiểu chào: qua ngày thì nhắc đủ tiến độ, cùng ngày thì chào ngắn;
- bước hiện tại và trạng thái "đã đủ, mời sang bước sau";
- HỒ SƠ ĐÃ CÓ và CÒN TRỐNG;
- kết quả Holland (luôn hiện, gọi nhóm bằng tên);
- rổ nghề và biểu mẫu;
- MỚI TRÊN WEB;
- việc hẹn, tóm tắt buổi trước;
- nhãn nhạy cảm của lượt.

## Hồ sơ (`app/schemas/journey.py`, cấu trúc trong `ho_so.yaml`)

| Trường | Nội dung |
|---|---|
| `current_step` | 0 làm quen · 1 hiểu bản thân · 2 hiểu nghề · 3 hiểu trường · 4 trải nghiệm và quyết định · 5 kế hoạch · 6 xong. Chỉ đổi qua tool `chuyen_buoc` |
| `slots` | Các ô bước 1 (`so_thich`, `kha_nang`, `tinh_cach`, `han_che`, `hoc_tap`, `uoc_mo`, `holland_phan_hoi`, `nguoi_khac_nhan_xet`, `mong_doi_o_nghe`, `lo_lang`). Mỗi mục: `text`, `quote`, `source` (chat/student), `edited`, `session_no` |
| `basket[]` | ≤5 nghề: `name`, `on_map`, `ly_do_chon`, `bieu_mau` (11 mục), `student_keys` (mục học sinh tự điền thì thư ký không ghi đè) |
| `schools`, `experience` | Biểu mẫu bước 3, 4 (học sinh tự điền) |
| `quyet_dinh` | `nghe`, `truong`, `ly_do`, `source` (chat qua `record_decision` / web) |
| `plan` | SMART: ước mơ, mục tiêu ngắn hạn, dài hạn, cam kết + `rows[]` (nhóm, cụ thể, kết quả, cách thức, nguồn lực, thời gian) |
| `appointments` | Việc hẹn, `by` agent hoặc thư ký |
| `sessions` | Meta từng buổi: `chat_session_id`, số lượt, `rolling_summary`, `summary` (chốt khi đóng buổi), phần đã nén. Lý do mở buổi (`first`/`new_day`/`returned`/`new_chat`) chỉ dùng trong lượt, không lưu |
| `cap_nhat_web[]` | Biểu mẫu nào vừa lưu trên web, `seen` |
| `safety_events[]` | Buổi, lượt, nhãn. **Không lưu nguyên văn** |
| `log`, `revision`, `test_json` | |

`JourneyService.view()` (cho `GET /journey`):
- thêm `steps` (trạng thái chưa/đang/vững, còn thiếu gì), `ho_so_labels`, và `welcome` (khi chưa có buổi nào);
- bỏ `log` và `safety_events`.

## Thư ký (`recorder.py`)

- LLM (`recorder/slots.md`) đọc tin nhắn của học sinh, câu agent vừa hỏi, hồ sơ hiện tại và rổ nghề. Đầu ra là `cap_nhat[]` (ô, thao tác, text, quote, nghề), `viec_hen_moi[]`, `viec_hen_xong[]` và `tom_tat_cuon`.
- `apply_slots` (code) mới là bên ghi thật vào hồ sơ:
  - lượt nhạy cảm thì không ghi ô nào;
  - kiểm trích dẫn;
  - ô phải có trong phiếu;
  - nghề phải có trong rổ;
  - không ghi trùng, không ghi đè mục `edited` hay `student_keys`;
  - việc hẹn trùng ≥ 60% thì bỏ.
- Buổi quá 30 lượt chưa nén thì tóm phần đầu, giữ nguyên 10 lượt cuối.
- Luật prompt thêm ngày 2026-12-16:
  - mỗi ý một mục;
  - câu cảm nhận về Holland luôn vào `holland_phan_hoi`;
  - chốt nghề/trường và điểm thi không ghi vào ô;
  - nhờ làm bài không phải sở thích.

## Tool

Bảng đầy đủ ở `app/services/companion/README.md`. Khác bản trước:
- bỏ `record_holland_hypothesis` và `view_holland_result` (bỏ giấu kết quả);
- bỏ mọi cổng chặn của bản đồ nghề và rổ;
- thêm `chuyen_buoc` và `record_decision`;
- thêm `search_knowledge` (Qdrant, collection `knowledge_vectors` của ETL) và `search_web` (Tavily), từ 2026-12-16 ([ADR 0018](../decisions/0018-tool-tra-cuu-kho-tri-thuc-va-web.md)):
  - tra khi học sinh hỏi về một nghề, ngành, trường (kho trước) hoặc số liệu theo năm (web);
  - không tra khi học sinh đang kể về mình, lượt nhạy cảm, chuyện ngoài lề;
  - tối đa 3 lần mỗi lượt, 12 s mỗi lần; lỗi thì tool trả câu dặn agent không đoán số.

## Cấu hình (`config/dev.yaml`, mục `companion:`)

| Khóa | Giá trị |
|---|---|
| `agent_model` | `gpt-5.4-mini`, `agent_reasoning_effort: none`, `agent_temperature: 0.8` |
| `recorder_model` | `gpt-5.4-mini` (effort `low`) |
| `guard_model` | `gpt-5.4-nano` (effort `low`) |
| `guard_enabled`, `guard_timeout_seconds` | `true`, `4` |
| `session_gap_hours` | `3` |
| `compress_after_turns`, `keep_last_turns` | `30`, `10` |
| `basket_max`, `max_turns`, `heartbeat_seconds` | `5`, `8`, `10` |
| `lock_wait_seconds`, `lock_ttl_seconds` | `20`, `180` |
| `lookup_max_per_turn`, `lookup_timeout_seconds` | `3`, `12` |
| `kb_results`, `web_results`, `lookup_chars` | `4`, `5`, `700` |

Ngoài mục `companion:`: `knowledge.min_score: 0.3` (bỏ đoạn kém liên quan), `search.depth: basic` (Tavily).

- Env ghi đè: `COMPANION_AGENT_MODEL`, `COMPANION_RECORDER_MODEL`, `COMPANION_GUARD_MODEL`, `INTERNAL_API_KEY`. Tra cứu: `TAVILY_API_KEY`, `KNOWLEDGE_QDRANT_URL`.
- `model_settings()` (`llm/agents_runtime.py`) chỉ gửi `temperature` cho model reasoning khi effort = `none`. Với effort khác, API trả lỗi 400.

## Kiểm thử

- `tests/unit`: 171 pass.
- `tests/live`: 8 file theo phần (thêm `test_live_lookup.py`), 2 kịch bản E2E (`test_live_e2e_happy.py`, `test_live_e2e_messy.py`) và 3 kịch bản persona có đo token, độ trễ, chi phí (`test_live_personas.py`), ghi báo cáo vào `tests/live/reports/`. Xem `tests/README.md`.
- Đo lường: `report_usage()` trong `llm/agents_runtime.py` ghi log `LLM usage …` sau mỗi lần chạy model; `add_usage_listener()` cho test đăng ký nhận; `tests/live/_metrics.py` tính chi phí.

## Chỗ chưa làm

- Kho tri thức (Qdrant) chưa có dữ liệu vì ETL chưa nạp; `search_knowledge` luôn trả nhánh "chưa tra được". `self_research_sources` trả nguồn tĩnh.
- Chưa có số đo chi phí đầy đủ (chờ chạy 3 kịch bản persona). Chạy thử 2 lượt: khoảng $0.007 lượt thường, khoảng $0.025 lượt có tra web.
- Golden set cho guard, thư ký và văn phong.
- Danh sách đầy đủ: [open-issues](../backlog/open-issues.md).
