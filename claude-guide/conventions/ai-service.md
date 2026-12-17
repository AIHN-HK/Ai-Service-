# Quy ước làm việc — AI-Service (`chatbot-service/`)

Quy ước chung cho cả workspace: [workspace.md](workspace.md). Mọi lệnh và đường dẫn dưới đây chạy từ `chatbot-service/`.

## Git

- **Remote:** `origin` = `https://github.com/AIHN-HK/AI-Service.git`.
- **Nhánh:** `main` là nhánh ổn định. Làm việc trên nhánh riêng (hiện là `p1`), rồi merge vào `main` qua Pull Request.
- **Hiện tại (2026-12-16): không commit.** Người dùng sẽ tạo repo mới cho AI-Service; `archive/` đã gitignore ([ADR 0013](../decisions/0013-archive-khong-vao-git.md)).
- **Commit message:** tiền tố ngắn kiểu `docs:`, `feat:`, `fix:`, `refactor:`, `chore:`.
- **Không ghi công Claude** (`Co-Authored-By`…) trong commit hay PR, xem [ADR 0002](../decisions/0002-khong-ghi-cong-claude.md).
- Chuyển file vào archive bằng `git mv` để giữ dấu vết rename.
- **Lịch sử repo cũ** (`SorixTech/chatbot-service`, 175 commit) nằm ở `../chatbot-service-old-git`:
  ```bash
  git --git-dir=../chatbot-service-old-git log --oneline
  ```

## Code cũ

- Logic không còn dùng thì chuyển vào `archive/` (giữ nguyên đường dẫn bên trong), không xóa. Hiện có `archive/v1/`, `archive/v1_core/` (LangGraph tối giản), `archive/prototype_slot/`, `archive/prototype_dong_hanh/`, `archive/tests/`.
- `archive/` không vào git, chỉ nằm trên máy.
- Code trong `archive/` không được import từ `app/`.

## Môi trường (máy dev Windows)

- Python của dự án: `.venv/Scripts/python.exe` (Python 3.12).
- Console Windows dùng cp1252. Khi chạy script in ra tiếng Việt, đặt `PYTHONIOENCODING=utf-8`.
- `.env` dùng tên container (`chatbot_mongo`, `chatbot_redis`, `chatbot_qdrant`). Khi chạy app ngoài Docker, đổi các host này thành `localhost`.
- **Docker chạy trong WSL** (không có Docker Desktop):
  ```bash
  wsl -e bash -lc 'cd /mnt/c/Users/ADMIN/OneDrive/Documents/PtitCareer/Workspace/chatbot-service && docker compose up -d redis mongodb qdrant'
  ```
  Compose mở cổng ở `127.0.0.1` **bên trong WSL**, nên uvicorn chạy trên Windows không tới được `localhost:27017`. **Cách đang dùng (2026-12-16): chạy cả service `app` trong compose** (`docker compose up -d --build app`); từ Windows gọi được `localhost:8000`.
- Container trong WSL chỉ sống khi còn một tiến trình `wsl`. WSL tắt giữa một lượt chat thì khóa học sinh trong Redis treo 180 giây (lượt sau nhận lỗi sau 20 giây chờ). Khi test lâu, giữ WSL bằng `wsl -e sleep 900` chạy nền.
- Không có Mongo thì `app/api/deps.py` tự dùng repo trong RAM (có cảnh báo trong log); hợp cho chạy thử, không giữ dữ liệu.
- Biến môi trường riêng của agent: `COMPANION_AGENT_MODEL`, `COMPANION_RECORDER_MODEL`, `COMPANION_GUARD_MODEL` (đổi model), `INTERNAL_API_KEY` (khóa cho REST `/api/v1/journey`; để trống chỉ được ở dev), `TAVILY_API_KEY` (tool `search_web`; đã có trong `.env`, không in ra), `KNOWLEDGE_QDRANT_URL` (tool `search_knowledge`; tên container `chatbot_qdrant` nên từ Windows không tới được).

## Chạy và kiểm thử

```bash
docker compose up -d --build                          # toàn bộ stack
docker compose up -d redis mongodb qdrant             # chỉ hạ tầng
uvicorn app.main:app --reload --port 8000             # app local

python -m pytest tests/unit -q                        # unit test, không gọi mạng (có contract WS, journey API)

# Gọi OpenAI thật; chạy từng file một
RUN_LIVE=1 python -m pytest tests/live/test_live_turn.py -q -s
RUN_LIVE=1 python -m pytest tests/live/test_live_recorder.py -q -s
RUN_LIVE=1 python -m pytest tests/live/test_live_multi_session.py -q -s
RUN_LIVE=1 python -m pytest tests/live/test_live_ws.py -q -s
# còn: test_live_intro, test_live_guard, test_live_web_update, test_live_lookup
# Kịch bản E2E (3–4 phút mỗi file, ghi báo cáo vào tests/live/reports/)
RUN_LIVE=1 python -m pytest tests/live/test_live_e2e_happy.py -q -s
RUN_LIVE=1 python -m pytest tests/live/test_live_e2e_messy.py -q -s
# 3 persona có đo token, độ trễ, chi phí; chạy từng nhân vật
RUN_LIVE=1 python -m pytest tests/live/test_live_personas.py -q -s -k lan    # hoặc hung, mai
```

Kiểm theo từng phần bằng file test nhỏ; không dùng notebook. Hai kịch bản E2E chỉ chạy khi cần đánh giá tổng thể (người dùng yêu cầu). Unit test dùng LLM giả trong `tests/unit/companion_fakes.py`.

Mốc test hiện tại (2026-12-17, cuối session 006, `tests/unit`): **171 pass, 0 fail**. Live tests bị skip khi không có `RUN_LIVE=1`. Một thay đổi không được làm giảm số test pass.

## Cập nhật Claude Guide

Guide nằm trong `chatbot-service/claude-guide/` (sẽ đi theo repo mới của AI-Service); `Workspace/CLAUDE.md` trỏ vào đây. Cách cập nhật: [`../README.md`](../README.md#cách-cập-nhật).
