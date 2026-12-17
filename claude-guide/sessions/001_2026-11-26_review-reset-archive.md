# Session 001 — Review v1, chuyển repo, archive logic cũ

- **Thời gian:** 2026-11-26 → 2026-12-08
- **Nhánh làm việc:** `staging-backup` (repo cũ) → `main` / `p1` (repo mới)
- **Mục tiêu:** Hiểu lại kiến trúc, tìm lỗi trong logic agent/tool, rồi dọn sạch để làm lại "cho chuẩn chỉ".

## Việc đã làm (theo thứ tự)

### 1. Đọc và giải thích kiến trúc
- Đọc `Dockerfile`, `docker-compose.yml`, `entrypoint.sh`, `app/core/graph.py`, các agent node, 7 tool, `SafeToolNode`, cache, `chat_service`, websocket.
- Rút ra điểm mấu chốt: "máy trạng thái 5 State" **không nằm trong graph** mà nằm trong `profile.state_tracker` lưu ở MongoDB; 10 agent node giống hệt nhau, chỉ khác prompt; chỉ tool `advance_state` được chuyển node.
- Tóm tắt: [architecture/ai-service-v1-legacy.md](../architecture/ai-service-v1-legacy.md).

### 2. Review lỗi graph và tool
- Tìm ra 8 lỗi nghiêm trọng, khoảng 15 lỗi logic theo từng tool và khoảng 8 lỗi trong `graph.py`.
- Nặng nhất: `advance_state` bị cache Redis 1 giờ; tool ghi Mongo nhưng không cập nhật state của graph; tool chạy song song ghi đè nhau; LLM tự vượt được guard; `user_id` do LLM điền.
- Chi tiết: [reviews/2026-11-26_v1-graph-tools-review.md](../reviews/2026-11-26_v1-graph-tools-review.md).

### 3. Xem lịch sử git repo cũ
- Repo cũ: `SorixTech/chatbot-service`, 175 commit, root commit `944eafc` (2026-01-05). Có 3 người đóng góp chính.
- Nhận xét: lỗi nặng nhất nằm ở **chỗ ghép** giữa cơ chế cache (giả định "tool không có tiền tố `update_`… thì không có side-effect") và tool `advance_state` thêm vào sau.

### 4. Chuyển sang repo mới, lịch sử sạch → [ADR 0001](../decisions/0001-repo-moi-lich-su-sach.md)
- Phát hiện file `archive/tests/performance/check_mongo.py` chứa chuỗi kết nối MongoDB Atlas có mật khẩu thật.
- Người dùng chọn: bắt đầu lịch sử sạch, lấy đúng thư mục hiện tại, **giữ nguyên mọi file**.
- Thư mục `.git` cũ được chuyển ra `../chatbot-service-old-git` (vẫn giữ đủ 175 commit). Repo mới được tạo với 216 file, khớp danh sách file cũ.
- Đã push lên `https://github.com/AIHN-HK/AI-Service`, nhánh `main`.

### 5. Bỏ ghi công Claude → [ADR 0002](../decisions/0002-khong-ghi-cong-claude.md)
- Amend commit đầu, force-push. `main` = `8a910d7 Initial commit`, chỉ đứng tên người dùng.

### 6. Viết lại README (nhánh `p1`)
- Sửa những chỗ README cũ sai so với code: tên biến môi trường (`KNOWLEDGE_QDRANT_*`), endpoint `/api/v1/chat/cancel`, response REST, các event WebSocket (`tool_start`, `queued`, `cancelled`, `end` kèm `usage`). Bỏ dòng "MIT" vì repo không có file LICENSE.
- Commit `379127a docs: rewrite README`. Người dùng đã merge qua **PR #1**, nên `main` giờ là `44bef2b`.

### 7. Chuyển logic v1 vào archive → [ADR 0003](../decisions/0003-archive-logic-v1.md), [ADR 0004](../decisions/0004-graph-toi-gian-giu-api-contract.md)
- 77 file được chuyển (bằng `git mv`) sang `archive/v1/`: graph, agents, features/tools, prompts, cache, LangMem store, schema 5 State, utils liên quan, `session_manager`, cùng docs, notebook, data và test của chúng.
- Viết lại `app/core/graph.py` (1 node `agent`), `app/schemas/state.py` và `app/services/chat_service.py`. Gỡ phần LangMem và session-end embed khỏi `main.py` và `websocket.py`.
- Tách class `TestUserSchemas` sang `archive/v1/tests/unit/test_user_schemas.py`.
- Kiểm tra: 63 pass, 1 fail. `test_tc03` fail cả trên code gốc. Smoke test bằng LLM giả cho thấy stream, `chat_async` và checkpoint đều đúng.
- Cập nhật `README.md`, `tests/README.md`, thêm `archive/v1/README.md`, thêm `data/.gitkeep`.

### 8. (2026-12-08) Rà cấu trúc thư mục, tạo Claude Guide
- Tạo thư mục `claude-guide/` trong `chatbot-service/` (sau đó được chuyển lên cấp workspace ở [session 002](002_2026-12-08_workspace-claude-guide.md)).

## Trạng thái cuối session

- `main` (remote) = `44bef2b`: code v1 đầy đủ và README mới.
- `p1` (local): đợt archive **đã stage, chưa commit**. `claude-guide/` (chưa stage) đã được chuyển ra cấp workspace ở session 002.
- Việc dở và vấn đề mở: [backlog/open-issues.md](../backlog/open-issues.md).

## Bài học

- Một hệ "agent + tool" cần **một nguồn sự thật duy nhất** cho trạng thái. v1 có tới 3 nguồn (state của graph, MongoDB, `profile_json` client gửi), và chúng lệch nhau.
- Cơ chế chung như cache tool phải đi kèm kiểm tra cho từng tool mới; quy tắc ngầm theo tên tool rất dễ vỡ.
- Không để LLM ghi JSON tự do vào những trường mà guard dựa vào.
