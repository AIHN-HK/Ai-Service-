# 0001 — Chuyển sang repo mới với lịch sử sạch

- **Ngày:** 2026-11-26
- **Trạng thái:** Đã áp dụng

## Bối cảnh
Code nằm ở repo `SorixTech/chatbot-service`, có 175 commit của nhiều người và nhiều nhánh thử nghiệm. Lịch sử chứa chuỗi kết nối MongoDB Atlas có mật khẩu thật (trong `check_mongo.py`). Người dùng muốn làm lại dự án ở một repo riêng.

## Quyết định
- Tạo repo mới `github.com/AIHN-HK/AI-Service` với **một commit đầu duy nhất**, chứa đúng trạng thái thư mục làm việc lúc đó (gồm cả thay đổi chưa commit).
- **Giữ nguyên mọi file**, không lọc file nhạy cảm (người dùng chọn).
- Không xóa lịch sử cũ: thư mục `.git` cũ được chuyển ra `../chatbot-service-old-git`.

## Lý do
- Lịch sử sạch nên mật khẩu trong các commit cũ không bị đẩy lên repo mới.
- Repo mới tách biệt hẳn khỏi tổ chức cũ.
- Giữ backup `.git` cũ để vẫn tra cứu được (`git --git-dir=../chatbot-service-old-git log`).

## Hệ quả
- Mất lịch sử blame/log trên repo mới. Muốn tra thì dùng backup.
- File `archive/tests/performance/check_mongo.py` vẫn chứa mật khẩu Atlas trên repo mới, xem [open-issues](../backlog/open-issues.md).
- Danh sách file được tái tạo theo `git ls-files` cũ và thêm bằng `git add -f`, nên các file từng bị `.gitignore` chặn nhưng đã được track (như `data/history/*.json`) vẫn được giữ.
