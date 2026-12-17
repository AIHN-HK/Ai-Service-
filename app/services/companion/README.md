# `app/services/companion/`: agent đồng hành

Phần xử lý một lượt chat. Module này không biết gì về WebSocket hay HTTP. Lớp `app/api` gọi `CompanionService.stream_turn()` và nhận lại từng đoạn chữ.

## Một lượt chat có 3 lần gọi LLM, do code điều phối

```
tin nhắn học sinh
   │
   ├─ khóa học sinh (Redis) → đọc Journey → cập nhật test_json → session.detect_session
   │
   ▼
① guard.py      Guard.classify()          gpt-5.4-nano, structured output, không có tool, quá 4 s thì bỏ qua
   │  nguy_hiem → crisis_reply() (câu cố định 111/115) + safety_events, KHÔNG gọi agent
   │  nhay_cam  → agent được báo "lượt nhạy cảm"; thư ký không ghi ô
   ▼
② companion_service.py  agent chính       gpt-5.4-mini (effort none, temperature 0.8), stream, có tool
   │  instructions = briefing.build_instructions(): system.md + thẻ bước hiện tại + bản tin
   │  buổi 1, lượt đầu: chèn câu chào cố định (welcome.md) làm tin assistant đầu tiên
   │  lưu 2 tin nhắn + Journey (đánh dấu đã xem cap_nhat_web) → nhả khóa
   ▼
③ recorder.py   Recorder.after_turn()     gpt-5.4-mini, chạy nền SAU khi Backend đã nhận `end`
      LLM chỉ đề xuất (SlotsOut JSON); apply_slots() (code) quyết định ghi hay không
```

Main agent **không gọi** thư ký và cũng không biết thư ký có tồn tại. Hai bên chỉ gặp nhau qua dữ liệu Journey.

## File

| File | Việc |
|---|---|
| `companion_service.py` | Điều phối một lượt (sơ đồ trên). `TurnRequest` vào; `TurnOutcome` (reply, guard, step, tools, thời gian token đầu) lưu ở `svc.last` |
| `guard.py` | `Guard.classify(text, previous_reply)` → `binh_thuong` / `nhay_cam` / `nguy_hiem`; `crisis_reply()` |
| `briefing.py` | Dựng 3 lớp instructions: `SYSTEM`, `step_card(n)`, `build_briefing(j, transition, sensitive)` |
| `tools.py` | 11 tool của agent và `TurnContext` (Journey, buổi, cờ nhạy cảm, nhật ký sự kiện, backend tra cứu `kb`/`web`) |
| `recorder.py` | Thư ký: `slots_prompt` → LLM → `apply_slots` (luật cứng); nén buổi dài |
| `session.py` | `detect_session`: buổi mới khi lần đầu chat, qua ngày (giờ VN), nghỉ ≥ 3 giờ, hoặc mở cuộc chat khác. `close_session` |
| `progress.py` | Tính tiến độ bằng code, không dùng LLM: `missing`, `step_ready`, `steps_view`, `can_finish` |
| `ho_so.py` | Đọc `app/prompts/companion/ho_so.yaml` (ô, biểu mẫu nghề, SMART, tiêu chí) |
| `labels.py` | Đọc `shared/labels.yaml` (nhãn trạng thái, câu "còn thiếu", mô tả khoảng nghỉ) |

## Tool của agent

| Tool | Việc | Ràng buộc |
|---|---|---|
| `chuyen_buoc(den_buoc)` | Đổi bước hiện tại | Từ 0 chỉ sang được 1; đi tới từng bước một; sang khi bước chưa vững vẫn được nhưng ghi log "sớm"; lùi lúc nào cũng được; sang 6 chỉ khi kế hoạch vững |
| `lookup_career_map` | Tra Bản đồ nghề ACT theo nhóm Holland, khu vực, tên nghề | — |
| `update_career_basket` | Thêm/bỏ nghề trong rổ | Chỉ tên nghề có trên bản đồ; tối đa 5 nghề |
| `read_student_forms` | Đọc biểu mẫu học sinh điền trên web (nghề, trường, trải nghiệm, kế hoạch) | — |
| `read_journey` | Đọc đầy đủ hồ sơ, kèm câu gốc của học sinh | — |
| `search_past_sessions` | Tìm tin nhắn các buổi trước (khớp từ trong Mongo) | — |
| `self_research_sources` | Nguồn để học sinh tự tìm hiểu | Nguồn tĩnh |
| `search_knowledge(query)` | Tra kho tri thức (Qdrant `knowledge_vectors`, ETL nạp) | Tối đa `lookup_max_per_turn` lần tra mỗi lượt (chung với `search_web`); chờ tối đa 12 s; bỏ đoạn có điểm < `min_score` |
| `search_web(query)` | Tìm web qua Tavily | Như trên; kết quả kèm tên trang và ngày |
| `record_appointment` | Ghi việc học sinh hẹn tự làm | Thư ký cũng tự bắt việc hẹn; trùng ≥ 60% thì bỏ |
| `record_decision(nghe, truong, ly_do)` | Ghi quyết định chốt nghề và trường | — |

Mô tả tool gửi cho LLM nằm ở `app/prompts/companion/tools/descriptions.yaml`. Câu trả lời ngắn của tool nằm ở `tools/replies.yaml`.

## Tra cứu: khi nào agent dùng `search_knowledge` / `search_web`

Luật nằm trong `system.md`, mục "Tra cứu thông tin", cùng thẻ bước 2 và 3.

| Tình huống | Tool |
|---|---|
| Học sinh hỏi về một nghề, ngành, trường cụ thể: làm gì hằng ngày, học gì, kỹ năng, môi trường, cơ hội việc làm | `search_knowledge` trước; không có thì `search_web` |
| Số liệu hoặc thông tin theo năm: điểm chuẩn, chỉ tiêu, học phí, phương thức xét tuyển, lương tham khảo, ngày hội tuyển sinh | `search_web`, từ khóa có tên trường, ngành và năm |
| Đang bàn về một nghề hoặc trường cụ thể và agent sắp nói thông tin về nó (bước 2, 3) | `search_knowledge` |
| Học sinh kể về bản thân (kể cả khi nhắc tới một nghề), tâm sự, lượt nhạy cảm, chuyện ngoài lề, nhờ làm bài | **Không tra** |
| Muốn điền hộ Biểu mẫu nghề hoặc Biểu mẫu trường | **Không tra để điền hộ**. Chỉ đưa 1–2 ý gợi mở kèm nguồn, để học sinh tự tìm |

Khi tra không được, tool báo cho agent biết thay vì báo lỗi:
- **Kho tri thức:** được nói khái quát theo hiểu biết chung (nói rõ là thông tin chung), không đưa số liệu.
- **Web:** không đoán số; chỉ chỗ để học sinh tự tra.

Số liệu chỉ được nói khi vừa tra web, kèm tên trang và năm, và luôn nhắc học sinh kiểm lại trên trang chính thức.

## Luật cứng của thư ký (`apply_slots`)

LLM của thư ký chỉ trả JSON `{cap_nhat[], viec_hen_moi[], viec_hen_xong[], tom_tat_cuon}`. Code mới là bên ghi thật vào hồ sơ:

1. Lượt nhạy cảm hoặc nguy hiểm: bỏ hết, chỉ cập nhật tóm tắt cuốn chiếu.
2. `quote` phải có thật trong tin nhắn của học sinh (`utils/text.quote_ok`), nếu không thì loại.
3. Khóa ô phải có trong `ho_so.yaml`, và ô đó phải cho thư ký điền.
4. Ô của nghề chỉ ghi khi nghề đó có trong rổ, và không ghi đè mục học sinh đã tự điền (`student_keys`).
5. Không ghi trùng. Không ghi đè mục học sinh đã sửa (`edited`).
6. Việc hẹn mới trùng ≥ 60% với việc đang mở thì bỏ.

Những đề xuất bị loại nằm trong `RecorderResult.dropped` và được ghi vào log.

## Tiến độ "vững" (`progress.py`, ngưỡng trong `ho_so.yaml`)

| Bước | Vững khi |
|---|---|
| 1 | Đủ các ô bắt buộc theo `toi_thieu` của từng ô (ví dụ sở thích ≥ 3) và có `holland_phan_hoi` |
| 2 | Rổ có 2–5 nghề; mỗi nghề có lý do chọn, lợi thế, khó khăn và ≥ 6/11 mục biểu mẫu |
| 3 | Mỗi nghề có ít nhất 1 trường kèm điểm chuẩn |
| 4 | Có ít nhất 1 trải nghiệm đã tự chấm, và đã có quyết định |
| 5 | Đủ phần đầu (ước mơ, mục tiêu, cam kết); ≥ 5 dòng, có nhóm học tập và kỹ năng mềm; mỗi dòng đủ cột SMART |

Bản tin báo agent khi bước hiện tại đã đủ, để agent mời học sinh sang bước sau. Frontend nhận trạng thái từng bước qua `steps` trong `GET /journey`.

## Kiểm thử

- **Unit** (LLM giả trong `tests/unit/companion_fakes.py`): `test_companion_service`, `test_guard`, `test_briefing`, `test_companion_tools`, `test_lookup_tools` (tool tra cứu, Tavily qua `httpx.MockTransport`, Qdrant giả), `test_recorder`, `test_session`, `test_progress`, `test_ho_so`, `test_prompts`.
- **Live** (`RUN_LIVE=1`): `test_live_lookup`, `test_live_guard`, `test_live_recorder`, `test_live_turn`, `test_live_intro`, `test_live_multi_session`, `test_live_web_update`, cùng 2 kịch bản E2E. Xem `tests/README.md`.
