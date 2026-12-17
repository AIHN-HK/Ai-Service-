# Claude Guide

Sổ tay của workspace PtitCareer (AI hướng nghiệp, 3 service): ghi lại **đã làm gì, đã quyết định gì và vì sao** qua từng session làm việc với Claude.

Mỗi session mới (của người hay của Claude) nên đọc file này và [`backlog/open-issues.md`](backlog/open-issues.md) trước khi bắt tay vào việc.

## Trạng thái nhanh (cập nhật 2026-12-17, cuối session 007)

**Trọng tâm hiện tại:**
- Agent đồng hành đã được **thiết kế lại** theo 5 bước của slide nghiệp vụ:
  - ô hồ sơ định sẵn;
  - prompt 3 lớp;
  - guard an toàn;
  - thư ký chạy nền.

  Đã test bằng 2 kịch bản E2E.
- Session 006 thêm tool tra kho tri thức (Qdrant của ETL) và tra web (Tavily), công cụ đo token, độ trễ, chi phí, và 3 kịch bản persona (chưa chạy).
- Session 007:
  - ETL bỏ Elasticsearch, ghi vào Mongo/Qdrant của AI-Service, có API cho **trang CMS** ([kiến trúc](architecture/etl-service.md));
  - chốt Backend là cổng vào duy nhất ([ADR 0019](decisions/0019-backend-la-cong-vao.md));
  - **kho tri thức đã có dữ liệu**: 18 tài liệu đăng, 480 đoạn.
- Việc tiếp theo (xem [session 006](sessions/006_2026-12-17_tra-cuu-va-do-luong.md#việc-buổi-sau-agent-ai)):
  - **thêm filter `status = published` cho `search_knowledge`** (agent đang đọc cả tài liệu nháp);
  - chạy 3 kịch bản persona, lấy số đo chi phí thật;
  - chỉnh văn phong (agent đang gợi ý nghề, có lượt quá dài);
  - golden set;
  - nối Backend/Frontend theo `Workspace/FE-HANDOFF.md` và [việc BE/FE](backlog/2026-12-16_viec-be-fe.md), gồm proxy và trang CMS;
  - commit nhánh `feat/cms-api` của ETL.

`realdata/` của ETL chứa tài liệu nghiệp vụ gốc; một phần đã nạp vào kho tri thức.

Guide này nằm trong `chatbot-service/claude-guide/`. `Workspace/CLAUDE.md` trỏ vào đây. Ở gốc Workspace còn có:
- `THIET-KE-AGENT.md`: thiết kế agent;
- `FE-HANDOFF.md`: trang và API cho bạn FE;
- `FE-MOCK-JOURNEY*.json`;
- `VIEC-CAN-QUYET.md`: câu hỏi còn mở về web.

| Service | Repo | Trạng thái |
|---|---|---|
| Backend (`Backend/`) | `AIHN-HK/Backend`, nhánh `feat/hanh-trinh-ai-service` (5 commit trên `d8a9fdc`, **chưa push**) | Client duy nhất của AI-Service. Gửi `user_id`, proxy `/api/v1/journey`, trắc nghiệm 5 mốc theo %, 1 bài và 1 khung chat mỗi học sinh ([session 008](sessions/008_2026-12-17_backend-noi-ai-service.md)). `pnpm run check` 331 pass. Chi tiết: `Backend/doc/hanh-trinh-ai-service.md` |
| Frontend (`Frontend/`) | clone ngày 2026-12-15, `main` | Chưa có trang Hành trình; luồng mới (đăng nhập mới dùng, 5 tab) đã mô tả trong `FE-HANDOFF.md` ([ADR 0016](decisions/0016-luong-web-dang-nhap-test-truoc-chat.md)) |
| AI-Service (`chatbot-service/`) | `AIHN-HK/AI-Service`, `main` = `44bef2b`; sẽ sang **repo mới** | `p1`, **không commit** ([ADR 0013](decisions/0013-archive-khong-vao-git.md)); `archive/` gitignore |
| ETL-Service (`knowledge-ingestion-service/`) | `AIHN-HK/ETL-Service`, `main` = `978452e`; nhánh `feat/cms-api` **chưa commit** | API cho CMS (tài liệu, đăng/gỡ, tra thử), ghi vào `chatbot_mongo`/`chatbot_qdrant`. Container `knowledge_etl` :8001. `tests/unit` 30 pass ([kiến trúc](architecture/etl-service.md)) |

Chi tiết AI-Service:

| Hạng mục | Trạng thái |
|---|---|
| Code chạy (`app/`) | Agent đồng hành ([kiến trúc](architecture/ai-service-companion.md)): guard (`gpt-5.4-nano`) → agent (`gpt-5.4-mini`, effort none, temp 0.8, 11 tool gồm `search_knowledge`, `search_web`) → thư ký (`gpt-5.4-mini`, chạy nền). WS 4 frame, Mongo `journeys` + `chat_messages`, REST `/api/v1/journey` (`/slots`, `/basket`, `/forms/*`, `/decision`) |
| Chạy thật | Docker trong WSL, cả `app` chạy trong compose. Image hiện tại build trước phần văn phong và tra cứu: cần `--build` lại. Qdrant đã có kho tri thức do ETL nạp (2026-12-17) |
| Test | `tests/unit` **171 pass, 0 fail**. Live: 8 file theo phần đều pass. E2E happy 23/25, messy 36/37 (hết tiêu chí cứng). 3 persona (`test_live_personas.py`) chưa chạy |
| Chưa xong | Agent gợi ý nghề, lượt quá dài, bịa lý do khi bị ngắt; chưa có golden set; chưa có số đo chi phí đầy đủ; `search_knowledge` chưa lọc `status`; frame `status` cho Frontend (để sau); README `docs/` cũ |

## Cấu trúc thư mục

| Thư mục | Nội dung | Khi nào thêm/sửa |
|---|---|---|
| [`sessions/`](sessions/) | Nhật ký từng session: mục tiêu, việc đã làm, kết quả, việc dở | Cuối mỗi session |
| [`decisions/`](decisions/) | Quyết định quan trọng theo dạng ADR (bối cảnh, quyết định, lý do, hệ quả) | Khi chốt một hướng đi khó đảo ngược |
| [`nghiep-vu/`](nghiep-vu/) | Tóm tắt tài liệu nghiệp vụ gốc, phân tích nghiệp vụ | Khi đọc thêm tài liệu hoặc chốt nghiệp vụ |
| [`architecture/`](architecture/) | Tổng quan 3 service + contract; kiến trúc từng service | Khi cấu trúc code hoặc contract thay đổi |
| [`reviews/`](reviews/) | Kết quả review/audit code, kèm vị trí lỗi | Sau mỗi đợt review |
| [`backlog/`](backlog/) | Vấn đề còn mở, hướng xây lại đề xuất | Khi phát hiện hoặc đóng một vấn đề |
| [`conventions/`](conventions/) | Quy ước làm việc: git, chạy test, môi trường | Khi đổi quy ước |

Tài liệu riêng của một service có tiền tố tên service (ví dụ `ai-service-…`). Đường dẫn code trong tài liệu đó tính từ thư mục của service.

## Mục lục

**Sessions**
- [001 — 2026-11-26 → 12-08: Review v1, chuyển repo, archive logic cũ (AI-Service)](sessions/001_2026-11-26_review-reset-archive.md)
- [002 — 2026-12-08: Dựng CLAUDE.md và Claude Guide ở cấp workspace](sessions/002_2026-12-08_workspace-claude-guide.md)
- [003 — 2026-12-08 → 12-15: Nghiệp vụ thực tế, prototype slot, chốt agent đồng hành trên Agents SDK](sessions/003_2026-12-14_agent-dong-hanh.md)
- [004 — 2026-12-15 → 12-16: Chốt phạm vi web/chat, đưa agent đồng hành vào `app/`](sessions/004_2026-12-15_agent-vao-app.md)
- [005 — 2026-12-16: Chạy Docker, chốt luồng web, thiết kế lại agent (5 bước, ô hồ sơ, guard), test E2E, văn phong và model](sessions/005_2026-12-16_thiet-ke-lai-agent.md)
- [006 — 2026-12-17: Tool tra kho tri thức và web, đo token và độ trễ, 3 kịch bản persona](sessions/006_2026-12-17_tra-cuu-va-do-luong.md)
- [007 — 2026-12-17: ETL bỏ Elasticsearch, dùng chung Mongo/Qdrant với AI-Service, API cho CMS, nạp kho tri thức](sessions/007_2026-12-17_etl-cms-kho-tri-thuc.md)
- [008 — 2026-12-17: Backend nối AI-Service mới, trắc nghiệm 5 mốc, một bài và một khung chat mỗi học sinh](sessions/008_2026-12-17_backend-noi-ai-service.md)

**Decisions**
- [0001 — AI-Service: chuyển sang repo mới với lịch sử sạch](decisions/0001-repo-moi-lich-su-sach.md)
- [0002 — Không ghi công Claude trong commit/PR](decisions/0002-khong-ghi-cong-claude.md)
- [0003 — AI-Service: chuyển toàn bộ logic v1 vào archive để làm lại](decisions/0003-archive-logic-v1.md)
- [0004 — AI-Service: graph tối giản, giữ nguyên contract API](decisions/0004-graph-toi-gian-giu-api-contract.md)
- [0005 — Đưa Claude Guide lên cấp workspace](decisions/0005-claude-guide-cap-workspace.md)
- [0006 — AI-Service tự lưu phiên chat bằng MongoDB](decisions/0006-ai-service-luu-phien-chat-bang-mongo.md)
- [0007 — AI-Service: một agent đồng hành tự dẫn dắt, bỏ state machine và slot](decisions/0007-agent-dong-hanh-thay-state-machine.md)
- [0008 — AI-Service: dùng OpenAI Agents SDK 0.20.0](decisions/0008-openai-agents-sdk.md)
- [0009 — Nội dung hội thoại do AI-Service giữ, Backend chỉ hiển thị](decisions/0009-lich-su-chat-do-ai-giu.md)
- [0010 — AI-Service tự phát hiện ranh giới buổi; hồ sơ theo học sinh](decisions/0010-buoi-va-ho-so-theo-hoc-sinh.md)
- [0011 — Trang Hành trình thay UC-05/06/07; chat lấp bước 1–2, học sinh tự điền 3–5](decisions/0011-trang-hanh-trinh-thay-uc5-7.md)
- [0012 — Hành trình lưu ở AI-Service (Mongo), Backend gọi qua REST nội bộ](decisions/0012-hanh-trinh-luu-o-ai-service.md)
- [0013 — `archive/` chỉ giữ trên máy; repo mới, tạm chưa commit](decisions/0013-archive-khong-vao-git.md)
- [0014 — Agent theo 5 bước có trạng thái, hồ sơ là các ô định sẵn, prompt 3 lớp](decisions/0014-agent-5-buoc-o-ho-so-3-lop-prompt.md)
- [0015 — Guard an toàn chạy trước agent](decisions/0015-guard-an-toan-truoc-agent.md)
- [0016 — Luồng web: phải đăng nhập mới dùng; làm trắc nghiệm xong mới chat](decisions/0016-luong-web-dang-nhap-test-truoc-chat.md)
- [0017 — Model cho agent, thư ký, guard; văn phong dài hơn có câu hỏi dẫn dắt](decisions/0017-model-va-van-phong-agent.md)
- [0018 — Agent tra kho tri thức (Qdrant) và web (Tavily) theo luật rõ ràng](decisions/0018-tool-tra-cuu-kho-tri-thuc-va-web.md)
- [0019 — Backend là cổng vào duy nhất; CMS gọi ETL qua Backend](decisions/0019-backend-la-cong-vao.md)
- [0020 — ETL bỏ Elasticsearch, dùng chung Mongo/Qdrant với AI-Service, tài liệu theo trạng thái cho CMS](decisions/0020-etl-dung-chung-ha-tang-ai-service-cho-cms.md)
- [0021 — Trắc nghiệm chấm 5 mốc theo %; mỗi học sinh một bài, "Làm lại từ đầu" xóa sạch](decisions/0021-trac-nghiem-5-moc-mot-bai.md)
- [0022 — Một khung chat cho mỗi học sinh; Backend không lưu tin nhắn](decisions/0022-mot-khung-chat-moi-hoc-sinh.md)

**Nghiệp vụ**
- [Quy trình hướng nghiệp 5 bước (tóm tắt PDF gốc)](nghiep-vu/quy-trinh-huong-nghiep.md)
- [Tư vấn thực tế của cô Hoa: quy tắc cho chatbot, trình tự buổi tư vấn, biến tấu cho đồ án](nghiep-vu/tu-van-thuc-te-co-hoa.md)

**Architecture**
- [Tổng quan 3 service và contract Backend ↔ AI-Service, Backend → ETL, ETL → AI-Service](architecture/system-overview.md)
- [ETL-Service: kho tri thức và API cho CMS](architecture/etl-service.md)
- [Backend: chấm điểm Holland, dữ liệu gửi sang AI, gợi ý nghề](architecture/backend-holland.md)
- [AI-Service: agent đồng hành trong `app/` (đang chạy, thiết kế lại 2026-12-16)](architecture/ai-service-companion.md)
- [AI-Service: core service LangGraph tối giản (đã cũ)](architecture/ai-service-current-core.md)
- [AI-Service: prototype agent đồng hành (đã cũ, giữ phần phương pháp)](architecture/ai-service-agent-dong-hanh.md) — trang HTML: [thiết kế agent](architecture/html/agent-dong-hanh.html), [module chat Backend–AI](architecture/html/module-chat.html)
- [AI-Service: kiến trúc v1 (5 State, đã archive)](architecture/ai-service-v1-legacy.md)

**Reviews**
- [2026-11-26 — AI-Service: review graph.py và các tool của v1](reviews/2026-11-26_v1-graph-tools-review.md)
- [2026-12-08 — AI-Service: lỗ hổng luồng & nghiệp vụ của v1, công nghệ đã dùng](reviews/2026-12-08_v1-luong-nghiep-vu.md)

**Backlog**
- [Vấn đề còn mở](backlog/open-issues.md)
- [AI-Service: hướng xây lại đề xuất](backlog/rebuild-roadmap.md)
- [Việc Backend + Frontend từ 2026-12-16 (kèm bảng API hành trình, CMS tri thức)](backlog/2026-12-16_viec-be-fe.md)

**Conventions**
- [Cấp workspace: cấu trúc, git, môi trường 3 service](conventions/workspace.md)
- [AI-Service: git, test, môi trường](conventions/ai-service.md)

## Cách cập nhật

1. Cuối session: thêm `sessions/NNN_YYYY-MM-DD_<chu-de>.md` theo mẫu của session 001/002. Ghi rõ session làm ở service nào.
2. Có quyết định mới: thêm `decisions/NNNN-<ten>.md`. Không sửa nội dung ADR cũ; nếu đổi ý thì viết ADR mới và đổi trạng thái ADR cũ thành "Thay thế bởi NNNN".
3. Cập nhật `backlog/open-issues.md`: chuyển việc đã xong sang mục "Đã đóng", ghi ngày.
4. Đổi contract giữa các service: cập nhật [`architecture/system-overview.md`](architecture/system-overview.md).
5. Cập nhật bảng **Trạng thái nhanh** và mục lục ở trên.
