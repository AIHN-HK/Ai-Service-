# 0021 — Trắc nghiệm chấm 5 mốc theo phần trăm; mỗi học sinh một bài, "Làm lại từ đầu" xóa sạch

- **Ngày:** 2026-12-17
- **Trạng thái:** Đã chốt, Backend đã làm (nhánh `feat/hanh-trinh-ai-service`, chưa merge). Frontend chưa làm. Trả lời câu C7 trong `Workspace/VIEC-CAN-QUYET.md`.

## Bối cảnh
- Backend chấm Có/Không (mỗi câu chọn Có được 1 điểm, nhóm 0–6), trong khi file nghiệp vụ `knowledge-ingestion-service/realdata/Câu hỏi.xlsx` dùng thang 5 mức kèm "Không rõ".
- Backend cho làm nhiều bài (`attemptNumber`). Hành trình và lịch sử chat ở AI-Service gắn theo học sinh và dựa trên kết quả test. Học sinh làm lại test mà hành trình vẫn giữ thì hồ sơ cũ dựa trên kết quả cũ, rất khó giải thích.
- Người dùng: "mỗi lần chỉ đc có 1 lịch sử test thôi muốn làm lại thì xóa journey đi"; nút xóa "do học sinh tự bấm"; "điểm từng mốc như vậy là chuẩn".

## Quyết định
- **Thang:** Rất không thích 0, Không thích 1, Bình thường 2, Thích 3, Rất thích 4; "Không rõ" là `null`, không tính.
- **Điểm nhóm** = `round(tổng / (số câu đã trả lời × 4) × 100)`, tức phần trăm 0–100. Nhóm toàn "Không rõ" tính 0. Phải có ít nhất một câu không phải "Không rõ".
- Giữ **bộ 36 câu** (6 câu mỗi nhóm). Cả 36 câu đều nằm trong 50 câu của file xlsx.
- Trường hợp đặc biệt theo %: mọi nhóm ≥ 2/3 là `ALL_HIGH`, ≤ 1/3 là `ALL_LOW`. Backend gửi `test_json.max_score: 100` để AI-Service tính cùng ngưỡng.
- **Mỗi học sinh một bài.** Đã có kết quả thì không tạo bài mới (409); đang có bài nháp thì làm tiếp bài đó.
- **"Làm lại từ đầu"** (`DELETE /test-session/mine`), học sinh tự bấm: xóa hành trình và lịch sử chat ở AI-Service **trước**, rồi xóa bài làm và phiên chat ở Postgres. AI từ chối (423, đang có lượt chat) hoặc lỗi (503) thì không xóa gì.

## Lý do
- Thang 5 mức phân biệt được "không thích" với "rất không thích", đúng tài liệu nghiệp vụ. Dùng phần trăm vì số câu được tính thay đổi theo số câu "Không rõ".
- Một bài cho mỗi học sinh giữ hồ sơ, chat và kết quả test luôn khớp nhau. Muốn đổi kết quả thì bắt đầu lại toàn bộ, không có trạng thái nửa cũ nửa mới.
- Xóa bên AI trước: nếu AI lỗi thì dữ liệu hai bên vẫn khớp và học sinh bấm lại được. Nếu xóa Postgres trước rồi AI lỗi, hành trình cũ sẽ còn lại ở Mongo.

## Hệ quả
- Kết quả cũ theo thang Có/Không không còn đúng thang; DB dev phải seed lại.
- Frontend phải đổi màn làm bài (6 lựa chọn), trang kết quả (đọc %, `answerValue` 0–4 hoặc null) và thêm nút "Làm lại từ đầu".
- Không còn lịch sử nhiều bài làm. Nếu sau này cần so sánh các lần làm thì phải quyết lại.
