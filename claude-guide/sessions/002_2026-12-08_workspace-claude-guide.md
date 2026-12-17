# Session 002 — Dựng CLAUDE.md và Claude Guide ở cấp workspace

- **Thời gian:** 2026-12-08
- **Thư mục làm việc:** `Workspace/` (chứa `Backend/`, `chatbot-service/`, `knowledge-ingestion-service/`)
- **Mục tiêu:** Chuẩn bị nền tài liệu ở cấp workspace trước khi bắt tay sửa AI-Service.

## Việc đã làm

### 1. Rà 3 service
- Backend (`AIHN-HK/Backend`, `main` = `aa1679b`), AI-Service (`AIHN-HK/AI-Service`, `p1`), ETL-Service (`AIHN-HK/ETL-Service`, `main` = `978452e`).
- AI-Service vẫn đúng như cuối session 001: `p1` có 93 thay đổi đang stage (77 rename, 11 sửa, 5 thêm), chưa commit.

### 2. Đọc contract Backend ↔ AI-Service
- Đọc `Backend/src/modules/chat/ai.service.ts`: mỗi lượt mở một WS mới tới `{AI_WS_URL}/ws/chat/{sessionId}`, chỉ chấp nhận frame `start`/`token`/`end`/`error`, hủy bằng cách đóng socket.
- Phát hiện các chỗ lệch với AI-Service (frame `queued`/`cancelled`/`tool_start`, `history` bị bỏ qua, không có `user_id`). Ghi vào [open-issues](../backlog/open-issues.md#tích-hợp-giữa-các-service).
- Tổng hợp: [architecture/system-overview.md](../architecture/system-overview.md).

### 3. Chuyển Claude Guide lên workspace → [ADR 0005](../decisions/0005-claude-guide-cap-workspace.md)
- `chatbot-service/claude-guide/` → `Workspace/claude-guide/`.
- Đổi tên: `architecture/current-core.md` → `ai-service-current-core.md`, `architecture/v1-legacy.md` → `ai-service-v1-legacy.md`, `conventions/workflow.md` → `conventions/ai-service.md`. Sửa link liên quan.
- Thêm `conventions/workspace.md`, `architecture/system-overview.md`, ADR 0005, session này.
- Tạo `Workspace/CLAUDE.md`.

## Trạng thái cuối session
- Chưa sửa code ở service nào.
- Việc tiếp theo: commit đợt archive trên `p1`, rồi chốt mô hình state cho AI-Service mới ([rebuild-roadmap](../backlog/rebuild-roadmap.md)), có tính tới contract với Backend.
