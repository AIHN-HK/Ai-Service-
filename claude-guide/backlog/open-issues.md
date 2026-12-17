# Vấn đề còn mở

Cập nhật: 2026-12-17 (cuối session 007). Khi đóng một mục, chuyển nó xuống phần **Đã đóng** và ghi ngày.

Trừ mục **Tích hợp giữa các service** và **ETL-Service**, các mục dưới đây thuộc AI-Service; đường dẫn tính từ `chatbot-service/`.

## Ưu tiên cao

- [ ] **(Làm ngày 2026-12-18) `search_knowledge` không lọc `status`** (`app/services/knowledge/search.py`, `QdrantKnowledgeBase.search`): agent đọc cả tài liệu nháp, gồm 2 kịch bản của cô Hoa có tên, lớp, trường thật của học sinh. Thêm `query_filter` `status = "published"` (có thể thêm lọc `category`). Payload ETL không còn `source`, nên `Hit.source` luôn rỗng: hiển thị theo `title` ([ADR 0020](../decisions/0020-etl-dung-chung-ha-tang-ai-service-cho-cms.md)). Sau khi sửa: thêm unit test cho filter, chạy `tests/live/test_live_lookup.py` trong compose với kho thật, chỉnh `knowledge.min_score`.
- [ ] **Tạo repo mới cho AI-Service và commit lần đầu** ([ADR 0013](../decisions/0013-archive-khong-vao-git.md)). Hiện không commit gì trên `p1`; `archive/` đã gitignore. Khi tạo repo: kiểm `.gitignore` (không `.env`, `archive/`, `.venv/`), `git status` sạch secret.
- [ ] **Mật khẩu MongoDB Atlas thật** từng nằm trong `archive/tests/performance/check_mongo.py:5` và có thể còn trong lịch sử repo `AIHN-HK/AI-Service`. Đổi mật khẩu trên Atlas nếu cluster còn dùng.

## Tích hợp giữa các service

Contract: [system-overview.md](../architecture/system-overview.md#contract-backend--ai-service). Danh sách việc cụ thể: [việc BE/FE 2026-12-16](2026-12-16_viec-be-fe.md).

- [ ] **Merge nhánh Backend `feat/hanh-trinh-ai-service`** ([session 008](../sessions/008_2026-12-17_backend-noi-ai-service.md)): 5 commit, chưa push. Phải đi cùng thay đổi Frontend.
- [ ] **Frontend chưa theo Backend mới:** màn làm bài 6 lựa chọn; `result.model.ts:30` báo lỗi khi `answerValue` khác 0/1; nút "Làm lại từ đầu"; một khung chat đọc `/journey/messages`. Xem `Workspace/FE-HANDOFF.md` mục 4.2, 4.5.
- [ ] Đặt `INTERNAL_API_KEY` giống nhau ở Backend và AI-Service trước khi lên môi trường thật. DB có bài thang Có/Không cũ thì seed lại. Bỏ route chat cũ và bảng `ChatMessage` khi Frontend đã chuyển. Chưa đo tải đồng thời.
- [ ] **Backend chưa có proxy CMS sang ETL** ([ADR 0019](../decisions/0019-backend-la-cong-vao.md)): `ETL_HTTP_URL`, key nội bộ, chỉ admin, upload stream. Chi tiết ở [việc BE/FE](2026-12-16_viec-be-fe.md#p1--cms-tri-thức-proxy-sang-etl). Frontend chưa có trang CMS.
- [ ] **Hiện trạng thái agent lên Frontend** (đề xuất, để sau; [session 006](../sessions/006_2026-12-17_tra-cuu-va-do-luong.md) mục 4). Lượt có tra web 6–9 s mới có chữ đầu, Frontend chỉ hiện "Câu hỏi đang chờ…". Đề xuất frame `status` (AI gửi khi gọi tool, cờ `companion.status_frames` mặc định tắt) → Backend nhận và đẩy `answer_status` → Frontend hiện "Đang tìm thông tin…". Backend hiện coi frame lạ là lỗi, nên phải sửa Backend trước khi AI bật cờ. Frontend làm được ngay bong bóng "đang suy nghĩ…" không cần đổi contract.

## Agent đồng hành (`app/services/companion/`)

Kiến trúc: [ai-service-companion.md](../architecture/ai-service-companion.md). Kết quả test E2E: [session 005](../sessions/005_2026-12-16_thiet-ke-lai-agent.md) mục 5.

- [ ] **Chạy 3 kịch bản persona** (`tests/live/test_live_personas.py`: Lan, Hùng, Mai; [session 006](../sessions/006_2026-12-17_tra-cuu-va-do-luong.md) mục 3). Đã soạn, người dùng xem trước, chưa chạy. Chạy từng nhân vật bằng `-k`, khoảng $0.6 cả 3.
- [ ] **Kiểm `search_knowledge` với kho thật** (kho đã có 18 tài liệu đăng, 480 đoạn): chạy `tests/live/test_live_lookup.py` trong compose, chỉnh `knowledge.min_score` (đang 0.3). Câu đúng chủ đề khi thử qua ETL đạt khoảng 0.56–0.69.
- [ ] Từ Windows không tới được `chatbot_qdrant` (`KNOWLEDGE_QDRANT_URL` trong `.env` là tên container). Test live trên Windows muốn dùng kho thật thì phải chạy trong compose, hoặc đặt URL mà Windows tới được.
- [ ] Lượt có tra web tốn gấp khoảng 2,5 lần lượt thường (input agent 11,4k). Nếu số đo persona cao: giảm `web_results` hoặc `lookup_chars`.
- [ ] Giá Tavily trong `tests/live/_metrics.py` ($0.008 mỗi lần tra basic) lấy theo gói trả theo lượt; kiểm lại gói của key đang dùng.
- [ ] **Agent gợi ý nghề** sau khi chuyển sang effort `none` và temperature 0.8 ("rất đáng để bạn đưa vào rổ"). Cần siết thẻ bước 2. Nếu vẫn gợi ý thì quay về effort `low` ([ADR 0017](../decisions/0017-model-va-van-phong-agent.md)).
- [ ] **Câu trả lời có lượt quá dài** (khoảng 370 từ, liệt kê cả 30 nghề). Giới hạn khoảng 120–200 từ, liệt kê tối đa 6–8 nghề rồi hỏi có muốn xem thêm không.
- [ ] **Agent bịa lý do khi lượt trước bị ngắt.** Bản tin nên báo lượt trước bị cắt (hoặc dặn agent nói là không rõ).
- [ ] **Mở chat mới trong cùng ngày mà agent nói "hôm trước".** Bản tin cần ghi rõ "cuộc chat mới, cùng ngày".
- [ ] **Lời trong chat khác ô học sinh đã tự sửa** (web ghi "họa sĩ", chat nói "streamer"): agent không hỏi lại. Thêm hướng dẫn vào `system.md`.
- [ ] Ở bước 0, khi học sinh chỉ chào "alo", agent hỏi luôn câu của bước 1 trong khi chưa chuyển bước.
- [ ] Thư ký vẫn có lúc ghi thêm ý của ô nghề vào ô bước 1 khi hồ sơ còn trống. Theo dõi khi có golden set.
- [ ] **Golden set**: bộ câu chuẩn cho guard (nhãn), thư ký (ô đúng), văn phong; chạy lại được để so model và prompt.
- [ ] **Đo token và chi phí thật.** Đã có công cụ: log `LLM usage …` sau mỗi lần chạy model, `add_usage_listener()`, `tests/live/_metrics.py`. Chạy thử 2 lượt: khoảng $0.007 lượt thường, khoảng $0.025 lượt có tra web. Còn chờ số đo đầy đủ từ 3 kịch bản persona.
- [ ] Báo cáo E2E chưa in các đề xuất thư ký bị `apply_slots` loại (`RecorderResult.dropped`).
- [ ] Bộ kiểm tra "lượt buồn không kéo về hành trình" trong `test_live_e2e_messy.py` bắt nhầm chữ "nghề".
- [ ] Kiểm `gpt-5.4-nano` (guard) có bị deprecated không. Một nguồn thứ ba ghi là từ 11/2026.
- [ ] Chưa có chỗ cho admin hoặc giáo viên xem `safety_events`.
- [ ] Kết quả tool không giữ sang lượt sau (chỉ lưu tên tool trong `chat_messages.tools`), nên agent có thể tra lại bản đồ mỗi lượt. Đo token trước khi sửa.
- [ ] `search_past_sessions` tìm bằng khớp từ trong Mongo, chưa dùng Qdrant. `self_research_sources` vẫn là nguồn tĩnh, chưa lấy từ ETL/CMS.
- [ ] Hỏi cô Hoa thứ tự **Trải nghiệm / Kế hoạch** (PDF và biên bản họp ngược nhau, xem [nghiệp vụ](../nghiep-vu/tu-van-thuc-te-co-hoa.md#3-mâu-thuẫn-chỗ-cần-chốt)). Hiện đặt Trải nghiệm là bước 4.
- [ ] Chưa đọc kỹ `transcript_Fun_Studio_Đại_học_Sư_Phạm.txt` trong `realdata/`. `final transcript*.txt` đã nạp vào kho dạng nháp ([session 007](../sessions/007_2026-12-17_etl-cms-kho-tri-thuc.md)).
- [ ] Transcript tư vấn thật chất lượng thấp; muốn dùng làm hội thoại mẫu hoặc persona cho golden set thì phải làm sạch.
- [ ] Image `chatbot_api` trong Docker WSL build trước phần đổi văn phong, model và tool tra cứu: chạy `docker compose up -d --build app` trước khi demo, nhớ đưa `TAVILY_API_KEY` vào môi trường container.

## ETL-Service (`knowledge-ingestion-service/`)

Kiến trúc: [etl-service.md](../architecture/etl-service.md). Chi tiết: README của repo ETL.

- [ ] **Commit nhánh `feat/cms-api` và mở PR vào `main`** khi người dùng đồng ý. Đặt secret `ETL_INTERNAL_API_KEY` cho `deploy-etl.yml`.
- [ ] **2 kịch bản của cô Hoa** (`final transcript*.txt`, đang nháp): ẩn tên học sinh rồi đăng, hay xóa.
- [ ] 5 bản ghi âm buổi tư vấn mẫu (nháp) trùng nội dung với bản chép. Giữ làm tư liệu hay xóa.
- [ ] `realdata/` chưa nạp: 3 transcript ASR thô (cần làm sạch), biên bản họp `transcript_phan_vai_2_role.txt` (tài liệu nội bộ), file ghi âm. `AIHN.pdf` là khóa luận không liên quan, có thông tin sinh viên: không nạp.
- [ ] `INTERNAL_API_KEY` của ETL đang trống (dev mở). Đặt key trước khi nối Backend.
- [ ] Test cũ `tests/test_*.py`, `tests/test_api.ipynb` cần dịch vụ thật và gọi API cũ: viết lại hoặc chuyển vào `archive/`.
- [ ] Upload đi qua Backend: Backend cần nới giới hạn body và stream file (audio tới 200 MB, `MAX_UPLOAD_MB`).
- [ ] Xử lý chạy nền bằng `BackgroundTasks` trong tiến trình: tối đa `PROCESS_CONCURRENCY` = 2 tài liệu cùng lúc; audio dài chiếm chỗ của tài liệu khác. Đủ cho lab; khi nhiều người dùng thì chuyển sang hàng đợi.
- [ ] Golden set RAG; so `text-embedding-3-small` với `large` (đổi phải đổi cả 2 phía, xóa collection, xử lý lại).
- [ ] Máy ngủ làm đồng hồ WSL lệch và đứt kết nối của script đang chạy. Khi nạp lô lớn, giữ máy thức.

## Core service (AI-Service)

- [ ] `/health` luôn trả `"healthy"` kể cả khi Mongo/Redis lỗi.
- [ ] `docs/*.md` (API_GUIDE, CLIENT_INTEGRATION, TESTING, WS_CANCEL_MIDDLEWARE) vẫn mô tả bản LangGraph cũ. Viết lại hoặc chuyển vào `archive/`. README gốc đã ghi chú.
- [ ] `tests/test_ws_chat.py` và `tests/performance/` gửi frame theo contract cũ (không có `sessionId`, chờ `cancelled`).

## Dọn dẹp sau archive

- [ ] `config/dev.yaml` và `app/core/config.py` còn khóa của v1 (`memory.longterm`, `langmem`, `cache.semantic`, `cache.tool`, `search`, `knowledge`). `tests/unit/test_config.py` vẫn kiểm các khóa này.
- [ ] `requirements.txt` còn `langgraph`, `langmem`, `redisvl`, `langchain-community` (app không còn dùng LangGraph) cùng gói dev (`pytest`, `locust`, `pandas`). Nên tách `requirements-dev.txt` khi lập repo mới.
- [ ] `app/services/llm/llm_client.py`, `app/database/qdrant_service.py`, `app/middleware/request_queue.py`: kiểm lại còn ai dùng không.
- [ ] `results/` ở gốc và `tests/performance/results/` trùng vai trò.

## Hạ tầng

- [ ] Ghim phiên bản `qdrant/qdrant`. Thêm healthcheck cho Qdrant.
- [ ] Compose đang đặt `APP_ENV=dev` (CORS `*`, cho phép REST không có `INTERNAL_API_KEY`) cho môi trường lab.
- [ ] Không có file LICENSE.

## Đã đóng

- [x] 2026-12-17: **Backend gửi `user_id`, proxy `/journey`, thôi lưu `ChatMessage`, phiên chat theo học sinh**; token rỗng vẫn chuyển lên Frontend; không làm xóa từng cuộc chat ([session 008](../sessions/008_2026-12-17_backend-noi-ai-service.md), [ADR 0021](../decisions/0021-trac-nghiem-5-moc-mot-bai.md), [ADR 0022](../decisions/0022-mot-khung-chat-moi-hoc-sinh.md)). Nhánh chưa merge.
- [x] 2026-12-17: **ETL-Service cấu hình không thống nhất** (Elasticsearch / Qdrant Cloud / Mongo 27018): bỏ Elasticsearch, ghi vào `chatbot_mongo` + `chatbot_qdrant` của AI-Service, có API cho CMS ([ADR 0020](../decisions/0020-etl-dung-chung-ha-tang-ai-service-cho-cms.md), [session 007](../sessions/007_2026-12-17_etl-cms-kho-tri-thuc.md)). ETL 30 unit pass, chạy thật đạt.
- [x] 2026-12-17: **Kho tri thức trống**: đã nạp 25 tài liệu, 480 đoạn, 18 tài liệu đăng.
- [x] 2026-12-17: **API gateway ở đâu**: Backend là cổng vào duy nhất, CMS đi qua Backend ([ADR 0019](../decisions/0019-backend-la-cong-vao.md)).

- [x] 2026-12-16: **Agent không có RAG / không tra được thông tin thật**: thêm `search_knowledge` (Qdrant của ETL) và `search_web` (Tavily), có luật khi nào tra, khi nào không ([ADR 0018](../decisions/0018-tool-tra-cuu-kho-tri-thuc-va-web.md)). 171 unit pass.

- [x] 2026-12-16: **Thiết kế lại agent** ([ADR 0014](../decisions/0014-agent-5-buoc-o-ho-so-3-lop-prompt.md)): 5 bước có `current_step`, ô hồ sơ trong `ho_so.yaml`, prompt 3 lớp, tiến độ tính bằng code, câu chào cố định, `cap_nhat_web`. Guard an toàn ([ADR 0015](../decisions/0015-guard-an-toan-truoc-agent.md)). 159 unit pass; 7 file live và 2 kịch bản E2E pass hết tiêu chí cứng ([session 005](../sessions/005_2026-12-16_thiet-ke-lai-agent.md)).
- [x] 2026-12-16: **Agent không ghi việc hẹn**: thư ký tự bắt việc hẹn (trùng ≥ 60% thì bỏ).
- [x] 2026-12-16: **Hay hỏi 2 câu một lượt; ghi chép tự do giọng biên bản**: văn phong mới (3 phần, một câu hỏi dẫn dắt ở cuối) và ô hồ sơ thay cho ghi chép tự do.
- [x] 2026-12-16: **Chưa test live Holland, bản đồ, rổ, form**: đã chạy trong kịch bản E2E happy.
- [x] 2026-12-16: **Chạy app thật với Mongo/Redis**: chạy cả `app` trong compose ở WSL; smoke test WS và REST đạt.
- [x] 2026-12-16: **Thư ký gộp ý, ghi sai ô Holland**: đổi sang `gpt-5.4-mini` và thêm luật prompt ([ADR 0017](../decisions/0017-model-va-van-phong-agent.md)).
- [x] 2026-12-16: **`agent_temperature` không có tác dụng** với model reasoning: agent dùng effort `none` + temperature 0.8.
- [x] 2026-12-16: Luồng web: phải đăng nhập, khách không làm trắc nghiệm, test xong mới chat ([ADR 0016](../decisions/0016-luong-web-dang-nhap-test-truoc-chat.md)).
- [x] 2026-12-16: README của AI-Service viết lại theo code hiện tại (gốc, `companion/`, `prompts/`, `tests/`).
- [x] 2026-12-16: Agent đồng hành vào `app/` (Agents SDK), WS chỉ phát 4 frame, khóa theo học sinh, Mongo `journeys` + `chat_messages`, REST hành trình. 135 unit pass, 4 live pass ([session 004](../sessions/004_2026-12-15_agent-vao-app.md)).
- [x] 2026-12-16: **Frame ngoài contract** (`queued`, `cancelled`, `tool_start`) đã bỏ cùng `websocket.py` cũ.
- [x] 2026-12-16: **`history` Backend gửi bị bỏ qua / nguồn lịch sử**: chốt AI giữ lịch sử ở `chat_messages` ([ADR 0012](../decisions/0012-hanh-trinh-luu-o-ai-service.md)).
- [x] 2026-12-16: **Giới hạn thời gian Backend**: token rỗng giữ kết nối mỗi 10 s khi gọi tool.
- [x] 2026-12-16: `test_tc03` và `tests/test_ws_cancellation.py` chuyển vào `archive/tests/` (kiểm hành vi trái contract).
- [x] 2026-12-16: `GET /api/v1/history/{id}` 404, checkpoint Redis không TTL: hết liên quan vì bỏ LangGraph checkpointer.
- [x] 2026-12-16: Circuit breaker không bao giờ mở (`state.decode` trên chuỗi đã decode) — đã sửa `app/middleware/circuit_breaker.py`.
- [x] 2026-12-16: Commit đợt archive / commit prototype: không làm nữa, thay bằng repo mới ([ADR 0013](../decisions/0013-archive-khong-vao-git.md)).
- [x] 2026-12-16: Vị trí `claude-guide/`: chốt ở `chatbot-service/claude-guide/`; `Workspace/CLAUDE.md` trỏ vào đây.
- [x] 2026-12-15: Phạm vi web/chat: trang Hành trình thay UC-05/06/07 ([ADR 0011](../decisions/0011-trang-hanh-trinh-thay-uc5-7.md)).
- [x] 2026-12-14: Chốt mô hình xử lý: agent đồng hành thay state machine/slot ([ADR 0007](../decisions/0007-agent-dong-hanh-thay-state-machine.md)), OpenAI Agents SDK 0.20.0 ([ADR 0008](../decisions/0008-openai-agents-sdk.md)), buổi và hồ sơ theo học sinh ([ADR 0010](../decisions/0010-buoi-va-ho-so-theo-hoc-sinh.md)).
- [x] 2026-12-08: Định dạng `test_json`, `profile_json` Backend gửi và cách Backend chấm Holland: đã mô tả ở [backend-holland](../architecture/backend-holland.md).
- [x] 2026-12-08: Chuyển Claude Guide lên cấp workspace, thêm `CLAUDE.md` ([ADR 0005](../decisions/0005-claude-guide-cap-workspace.md)).
- [x] 2026-11-26: Chuyển sang repo mới, lịch sử sạch ([ADR 0001](../decisions/0001-repo-moi-lich-su-sach.md)).
- [x] 2026-11-26: Bỏ ghi công Claude ([ADR 0002](../decisions/0002-khong-ghi-cong-claude.md)).
- [x] 2026-11-26: README viết lại cho khớp code, đã merge qua PR #1.
- [x] 2026-11-26: Archive logic v1 ([ADR 0003](../decisions/0003-archive-logic-v1.md)).
