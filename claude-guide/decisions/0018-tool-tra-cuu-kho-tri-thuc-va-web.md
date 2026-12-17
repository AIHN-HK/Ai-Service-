# 0018 — Agent tra kho tri thức (Qdrant) và web (Tavily) theo luật rõ ràng

- **Ngày:** 2026-12-16
- **Trạng thái:** Đã chốt. Tra kho tri thức chỉ có tác dụng khi ETL nạp xong dữ liệu.

## Bối cảnh
- Agent chỉ có dữ liệu tĩnh (bản đồ nghề, mô tả Holland) và luật "không nói số liệu". Học sinh hay hỏi những câu cần thông tin thật: nghề đó làm gì hằng ngày, điểm chuẩn, học phí, lương.
- ETL-Service (người dùng đang sửa) ghi tài liệu vào Qdrant, collection `knowledge_vectors`, embedding `text-embedding-3-small`. AI-Service đã có Qdrant trong compose nhưng chưa có tool nào đọc.
- Số liệu như điểm chuẩn, học phí đổi theo năm, nên không thể chỉ dựa vào kho tri thức.

## Quyết định
- Thêm 2 tool cho agent:
  - `search_knowledge(query)`: tìm trong kho tri thức của ETL (Qdrant). Dùng **trước** cho câu hỏi về một nghề, ngành, trường;
  - `search_web(query)`: tìm web qua Tavily (`search_depth: basic`). Dùng cho số liệu theo năm (điểm chuẩn, học phí, lương) hoặc khi kho không có.
- **Không tra** khi:
  - học sinh đang kể về bản thân, kể cả khi có nhắc tên nghề;
  - lượt nhạy cảm;
  - chuyện ngoài lề, nhờ làm bài.
- **Không** dùng kết quả tra để điền biểu mẫu thay học sinh; chỉ đưa 1–2 ý kèm nguồn rồi để học sinh tự tìm hiểu tiếp.
- **Số liệu** chỉ được nói khi lấy từ `search_web`, kèm tên trang và năm.
- **Giới hạn:** tối đa 3 lần tra mỗi lượt, 12 s mỗi lần, mỗi đoạn kết quả cắt còn 700 ký tự.
- **Khi tra lỗi:** tool trả câu dặn agent thay vì báo lỗi:
  - kho tri thức không có → được mô tả nghề ở mức chung, nói rõ là thông tin chung, không đưa số;
  - web không có → không đoán số, chỉ nguồn để học sinh tự tra.
- Cấu hình: `knowledge.min_score`, `search.depth`, `companion.lookup_*`, `kb_results`, `web_results`, `lookup_chars`. Key: `TAVILY_API_KEY`, `KNOWLEDGE_QDRANT_URL`.

## Lý do
- Tách hai nguồn: kho tri thức là dữ liệu đã duyệt (sau này quản lý qua CMS), web là thông tin mới nhưng cần nguồn. Agent ưu tiên nguồn đã duyệt.
- Luật "khi nào KHÔNG tra" cần thiết: lần test live đầu, agent gọi `search_knowledge` ngay ở lượt học sinh kể chuyện có nhắc tên nghề, làm lượt chậm hơn mà không có ích.
- Tra lỗi mà để agent tự xử lý thì agent có lúc từ chối trả lời hẳn. Câu dặn cụ thể giữ được cuộc trò chuyện mà không bịa số.

## Hệ quả
- Lượt có tra web tốn hơn và chậm hơn (số đo session 006: input của agent 11,4k so với 4,8k, token đầu 6–9 s so với khoảng 5 s, thêm khoảng $0.008 Tavily mỗi lần tra).
- Học sinh chờ lâu hơn ở lượt có tra cứu, nên có đề xuất frame `status` để Frontend hiện "Đang tìm…" (để sau, cần đổi contract).
- Kho tri thức phụ thuộc định dạng ETL ghi (tên collection, model embedding, trường payload). ETL đổi thì phải sửa `QdrantKnowledgeBase`.
