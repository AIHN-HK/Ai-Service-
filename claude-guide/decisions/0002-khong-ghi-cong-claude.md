# 0002 — Không ghi công Claude trong commit/PR

- **Ngày:** 2026-11-26
- **Trạng thái:** Đã áp dụng, là quy ước lâu dài

## Bối cảnh
Commit đầu tiên của repo mới có dòng `Co-Authored-By: Claude …`, khiến GitHub hiển thị Claude là contributor.

## Quyết định
- Không thêm dòng `Co-Authored-By` hay bất kỳ dòng ghi công Claude nào vào commit message và mô tả PR của dự án này.
- Commit đầu đã được amend lại và force-push (`8a910d7`).

## Hệ quả
- Mọi commit chỉ đứng tên người dùng.
- Quy ước này cũng được lưu trong memory của Claude Code cho dự án, nên các session sau tự tuân theo.
