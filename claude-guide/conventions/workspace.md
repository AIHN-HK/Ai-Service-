# Quy ước làm việc — cấp workspace

Áp dụng cho cả 3 service. Quy ước riêng của AI-Service: [ai-service.md](ai-service.md).

## Cấu trúc

- `Workspace/` **không phải** git repo. Mỗi service là một repo riêng (tổ chức `AIHN-HK`), commit và mở PR trong đúng repo của service đó.
- `claude-guide/` và `CLAUDE.md` ở cấp workspace là tài liệu làm việc, không thuộc repo nào ([ADR 0005](../decisions/0005-claude-guide-cap-workspace.md)). Workspace nằm trong OneDrive nên được đồng bộ theo OneDrive, không theo git.

## Git (mọi repo)

- `main` là nhánh ổn định. Làm việc trên nhánh riêng rồi merge qua Pull Request.
- Commit message có tiền tố ngắn: `docs:`, `feat:`, `fix:`, `refactor:`, `chore:`, `test:`.
- **Không ghi công Claude** (`Co-Authored-By`…) trong commit hay PR ([ADR 0002](../decisions/0002-khong-ghi-cong-claude.md)).
- Không commit `.env`. AI-Service và ETL-Service đều có `.env` chứa secret thật trên đĩa.

## Sửa một service khi service khác phụ thuộc vào nó

- Thay đổi contract giữa các service (đường dẫn WS, định dạng frame, tên trường JSON) phải được đối chiếu với code phía bên kia trước khi làm. Contract hiện tại: [system-overview.md](../architecture/system-overview.md#contract-backend--ai-service).
- Backend chỉ để lấy context, không sửa. Mọi chỗ lệch contract được xử lý ở phía AI-Service hoặc ETL.
- ETL ghi vào Mongo/Qdrant của AI-Service ([ADR 0020](../decisions/0020-etl-dung-chung-ha-tang-ai-service-cho-cms.md)). Đổi payload Qdrant hay model embedding ở ETL thì phải sửa `chatbot-service/app/services/knowledge/search.py` cùng lúc.

## Môi trường (máy dev Windows)

| Service | Môi trường | Kiểm tra |
|---|---|---|
| Backend | Node 24, pnpm (`pnpm install --frozen-lockfile`) | `pnpm run check` (typecheck, lint, kiến trúc, unit test, build); `pnpm run test:e2e` cần Postgres + `redis-server` |
| AI-Service | `chatbot-service/.venv/Scripts/python.exe` (3.12) | Xem [ai-service.md](ai-service.md#chạy-và-kiểm-thử) |
| ETL-Service | `knowledge-ingestion-service/.venv` (3.12 trên Windows; image Docker 3.11). Cài: `pip install -r requirements-dev.txt` | `python -m pytest -q` chạy `tests/unit` (Mongo, Qdrant, embedding giả; 30 pass). Chạy thật: compose trong WSL, cần compose AI-Service chạy trước (`mongodb`, `qdrant`). Xem README của repo |

Console Windows dùng cp1252: khi chạy Python in tiếng Việt, đặt `PYTHONIOENCODING=utf-8`.

## Ngôn ngữ

Tài liệu trong `claude-guide/` viết bằng tiếng Việt. Tên file, nhánh, commit message dùng tiếng Anh hoặc tiếng Việt không dấu.
