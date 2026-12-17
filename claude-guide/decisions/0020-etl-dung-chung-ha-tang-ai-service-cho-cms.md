# 0020 — ETL bỏ Elasticsearch, dùng chung Mongo/Qdrant với AI-Service, quản lý tài liệu theo trạng thái cho CMS

- **Ngày:** 2026-12-17
- **Trạng thái:** Đã chốt. Code ở nhánh `feat/cms-api` của `AIHN-HK/ETL-Service`, chưa merge.

## Bối cảnh
- ETL có hai bộ ghi (Elasticsearch và Qdrant) và cấu hình lệch nhau (Mongo cổng 27018, db `knowledge_db`, Qdrant Cloud). Ngoài ra còn script dựng hạ tầng riêng (`docker-compose.infra.yml`, "nhánh database").
- AI-Service đã có sẵn Mongo và Qdrant trong compose, và đọc kho tri thức ở `knowledge_ingestion` / `knowledge_vectors` (tool `search_knowledge`, [ADR 0018](0018-tool-tra-cuu-kho-tri-thuc-va-web.md)).
- Trang CMS cần quản lý tài liệu: tải lên, xem, đăng, gỡ, xóa, xử lý lại. Agent chỉ được dùng tài liệu đã duyệt.

## Quyết định
- **Bỏ Elasticsearch** (chuyển vào `archive/`). ETL không giữ hạ tầng riêng.
- **Ghi vào hạ tầng của AI-Service:** Mongo `chatbot_mongo` db `knowledge_ingestion`, Qdrant `chatbot_qdrant` collection `knowledge_vectors`. Container ETL nối vào mạng `chatbot-service_chatbot_network`.
- **Mỗi file tải lên là một tài liệu** trong Mongo `documents`:
  - trạng thái `processing → draft | failed`, rồi `draft ⇄ published`;
  - `reprocess` đưa về `processing`, xong về `draft`;
  - chống trùng bằng `sha256` của file;
  - giữ file gốc ở `data/files/`.
- **Mỗi đoạn là một điểm Qdrant**, mang theo `status`, `category`, `tags`, `title`, `source_type`, `doc_id`, `chunk_index`, `content`.
  - Đăng/gỡ và sửa thông tin chỉ đổi payload, không embed lại.
  - **Bên đọc phải lọc `status = "published"`.**
- **6 nhóm cố định** trong config: `nghe`, `nganh_truong`, `ky_nang`, `faq`, `tu_van_mau`, `khac`.
- **Không sửa từng đoạn.** Muốn đổi nội dung thì sửa file rồi nạp lại hoặc xử lý lại.
- **Giữ `text-embedding-3-small`** (1536 chiều), trùng với AI-Service. Đổi sang `large` để sau, khi có golden set RAG.

## Lý do
- Một chỗ lưu duy nhất nên không phải đồng bộ giữa hai hệ. AI-Service đọc thẳng điểm ETL vừa ghi.
- Lưu trạng thái trong payload cho phép đăng/gỡ tức thì mà không tốn tiền embed lại.
- Giữ file gốc để tải về, xử lý lại khi đổi cách chia đoạn hoặc đổi model embedding.
- Sửa từng đoạn làm lệch với file gốc và phức tạp hóa việc xử lý lại; nạp lại file là đủ cho quy mô hiện tại.
- Chi phí nạp cả kho hiện tại dưới $0.05, nên đổi model hay nạp lại đều rẻ.

## Hệ quả
- ETL phụ thuộc compose của AI-Service: AI-Service phải chạy trước để có mạng và CSDL. Trên VPS cũng vậy.
- `search_knowledge` (AI-Service) phải thêm filter `status`. Hiện chưa có, xem [open-issues](../backlog/open-issues.md).
- Payload không còn `source` (đường dẫn file). Bên đọc dùng `title`.
- Đổi model embedding phải đổi đồng thời 2 phía, xóa collection rồi xử lý lại toàn bộ.
