# 0013 — `archive/` chỉ giữ trên máy; AI-Service sẽ sang repo mới, tạm chưa commit

- **Ngày:** 2026-12-15
- **Trạng thái:** Đã chốt. Bổ sung cho [ADR 0003](0003-archive-logic-v1.md) (archive vẫn giữ, nhưng không đưa vào git).

## Bối cảnh
- Nhánh `p1` có 93 thay đổi archive v1 đang stage, cộng với prototype chưa track. Giờ thêm cả agent mới trong `app/`.
- Người dùng: "ignore hết bởi vì tôi sẽ tạo 1 repo mới, chưa cần commit gì cả".

## Quyết định
- Thêm `archive/` vào `.gitignore`. Chạy `git rm -r --cached archive/`: file vẫn còn trên đĩa, chỉ bỏ khỏi index.
- Dữ liệu tri thức chuyển sang `data/knowledge/` (`act_map.json`), được giữ lại bằng `!data/knowledge/*.json`.
- **Không commit** trên `p1` cho tới khi người dùng tạo repo mới.
- Quy tắc cũ vẫn giữ: code cũ chuyển vào `archive/` (dùng `git mv` nếu file đang được track), `app/` không import từ `archive/`.

## Hệ quả
- Các mục "commit đợt archive" và "commit prototype" trong backlog không còn cần làm.
- Lịch sử của prototype và v1 chỉ còn trên máy này. Muốn giữ lâu dài thì sao lưu riêng.
- Repo mới nên gồm: `app/`, `config/`, `data/knowledge/`, `scripts/`, `tests/`, `claude-guide/`, `docker-compose.yml`, `Dockerfile`, `requirements.txt`, `.env.example`. Không có `.env`, `archive/`, `.venv/`.
