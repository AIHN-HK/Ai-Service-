# Tư vấn thực tế của cô Hoa: biên bản họp và 2 buổi tư vấn thật

Đọc ngày 2026-12-14. Nguồn trong `knowledge-ingestion-service/realdata/`:

| File | Là gì | Độ tin cậy |
|---|---|---|
| `transcript_phan_vai_2_role.txt` | Biên bản họp nhóm với cô Hoa (tư vấn viên) về việc chatbot nên/không nên làm gì | Đã được viết lại ("Kịch bản… bản đầy đủ chi tiết, 2 vai"), nhiều khả năng bằng AI. Nội dung khớp với 2 buổi thật |
| `transcript_Tu_van_HN.txt`, `transcript_Tu_van_HN -2.txt` | Bản ghi từ audio 2 buổi cô Hoa tư vấn 2 học sinh | Chất lượng thấp: toàn chữ hoa, không tách người nói, nhận dạng sai ("TRÁCH NHIỆM" = trắc nghiệm, "HOLLEN" = Holland). Dùng để hiểu trình tự; muốn làm hội thoại mẫu thì phải làm sạch |
| `transcript_Fun_Studio_Đại_học_Sư_Phạm.txt`, `final transcript*.txt` | Chưa đọc. File Fun Studio cùng ngày 10/3 với biên bản họp, có thể là bản thô của buổi họp | — |

Quy trình 5 bước trong PDF: [quy-trinh-huong-nghiep.md](quy-trinh-huong-nghiep.md).

## 1. Quy tắc cô Hoa đặt cho chatbot

| Tình huống | Chatbot phải | Không được |
|---|---|---|
| Mở đầu | Hỏi trước bằng câu "mồi" ("Căn cứ vào đâu để chọn nghề?"). Ngoài đời cô hỏi gần 1 tiếng mới tới kết quả trắc nghiệm | Mở đầu bằng "Điểm cao nhất của bạn là C…" |
| Kết quả Holland | Phân tích kỹ ưu nhược điểm từng nhóm, vì học sinh không đọc trang kết quả | Đọc lại kết quả theo khuôn |
| Gợi ý nghề | Chiếu kết quả sang Bản đồ thế giới nghề nghiệp (ACT): nhóm → khối ngành → danh sách nghề, rồi hỏi "bạn hứng thú nghề nào?" | Nói thẳng "bạn hợp với Giáo viên tiểu học" (áp đặt, vừa thiếu vừa thừa) |
| Hỏi một nghề / thuật ngữ | Mô tả khái quát, yêu cầu tự tìm hiểu, đưa link nguồn | Trình bày từ A tới Z |
| Học sinh xin "chi tiết" | Trả lời đủ 9 mục của biểu mẫu nghề | Tách thành nhiều lượt ngắn |
| Trường | Để học sinh tự tìm (khối thi, điểm chuẩn, chỉ tiêu). Đưa điểm chuẩn thì hỏi tiếp "học lực em có đáp ứng không?" | Đưa con số rồi thôi |
| Khó khăn | Chỉ xét khó khăn với bản thân (nói ngọng mà muốn làm giáo viên), rồi hỏi cách rèn | Nói rủi ro chung của ngành |
| Không chấp nhận kết quả test | Gợi ý đi trải nghiệm để tự nhận ra | Ép chấp nhận |
| Gia đình phản đối | Trung lập; khuyên hỏi lý do của bố mẹ, tự đánh giá, rồi trình bày kế hoạch rõ ràng | Đứng về một phía |
| Kiểm chứng | Trải nghiệm thật 1–2 ngày (đứng phòng lab, bán quần áo, ngồi phòng khám). Đọc trên mạng chỉ là rà soát | Coi test và đọc tài liệu là đã kiểm chứng |
| Kế hoạch | Kế hoạch học tập: năm 1 đại học làm gì, CLB, kỹ năng mềm, thời gian, ai hỗ trợ. Chatbot hỏi để học sinh tự điền, mất 2–3 buổi | Viết hộ, hoặc chấp nhận mục tiêu suông |

Tinh thần chung: **học sinh tự tìm hiểu và tự quyết định; chatbot dẫn dắt bằng câu hỏi, không đưa đáp án.**

## 2. Trình tự một buổi tư vấn thật

1. **Mở đầu:** giới thiệu, cam kết bảo mật; hỏi mong muốn, đã nghĩ tới nghề nào, vì sao (học sinh 2: "do mẹ bảo").
2. **Câu mồi và Cây nghề nghiệp:** quả = điều mong muốn (lương, ổn định, môi trường, vị trí xã hội); rễ = điều quyết định (khả năng, sở thích, học lực, tính cách, giá trị nghề).
3. **Khai thác bám hành vi thật:**
   - sở thích: "làm cả ngày không chán"; tách thói quen với sở thích, thích nhưng chưa giỏi với khả năng;
   - khả năng: ai khen gì, vai trò trong nhóm, có thuyết phục được ai, có giảng bài cho bạn không;
   - tính cách qua tình huống: kế hoạch bị đổi có khó chịu không, có giơ tay làm lớp trưởng không;
   - đôi khi cho tự chấm 1–10. Mỗi chi tiết được gắn với một nét (viết sổ đầu bài nhiều năm → cẩn thận, chỉn chu).
4. **Cô đoán nhóm Holland trước khi xem điểm.**
5. **Đối chiếu với điểm test:** học sinh đọc mô tả từng nhóm và **tự đánh giá mình giống bao nhiêu %** (HS1: S 15, A 12, R 10 → S 70%, A 40%, R 20%; HS2: C 10, E 9, A 7 → C 80%, S 60%). Bước tự đánh giá % **không có trong PDF**.
6. **Diễn giải bằng lục giác Holland:** S–R đối lập (nói nhiều xong mất năng lượng), A–S gần nhau.
7. **Chiếu sang bản đồ ACT:** R → Kỹ thuật, I → Khoa học và công nghệ, A → Nghệ thuật, S → Dịch vụ xã hội, E → Quản trị và bán hàng, C → Vận hành kinh doanh. Học sinh chọn nhóm ngành rồi chọn nghề. HS2 có C cao nhất nhưng không thích nghề nào trong khối C, chuyển sang khối của S và chọn được 3 nghề.
8. **Gỡ băn khoăn:** lo lương thấp, lo điểm chuẩn ("chọn nghề trước, chọn trường sau").
9. **Bài về nhà:** mỗi nghề một biểu mẫu 9 mục, hạn ~2 tuần; mục 8–9 (lợi thế, khó khăn với bản thân) điền từ buổi tư vấn; hỏi bố mẹ, bạn bè, cô chủ nhiệm nhận xét về mình.

Một buổi ~1 tiếng chỉ đi hết Bước 1 và đầu Bước 2 (chọn rổ nghề). Phần còn lại học sinh làm ở nhà rồi quay lại → **tư vấn kéo dài nhiều buổi**.

## 3. Mâu thuẫn, chỗ cần chốt

1. **Thứ tự Kế hoạch / Trải nghiệm.** PDF và bảng quy trình trên tường (buổi 2): Bước 4 Trải nghiệm, Bước 5 Kế hoạch. Biên bản họp: nhóm tóm "Kế hoạch rồi mới Trải nghiệm", cô Hoa nói "Đúng rồi". **Cần hỏi lại cô Hoa.** Prototype hiện theo thứ tự của PDF.
2. **Thời điểm dùng kết quả test.** Backend gắn mỗi `ChatSession` với một `attemptId`, nên học sinh làm test xong mới chat được và `test_json` có ngay từ lượt đầu. AI phải có sẵn kết quả nhưng giữ lại tới khi hiểu bản thân đủ (lỗi của V1 là mở đầu bằng kết quả).
3. **Nhiều buổi, có việc về nhà.** AI phải tự giữ hồ sơ theo học sinh, cần định danh ổn định qua các cuộc chat (`user_id`).

## 4. Biến tấu cho đồ án (người dùng chốt 2026-12-14)

- Trọng tâm kỹ thuật: agent **quản lý ngữ cảnh nhiều buổi** và **đánh giá mức hoàn thiện** hành trình. Không làm tính năng điền form riêng cho bước 4–5.
- Agent là **người đồng hành**, không giao nhiệm vụ. Biểu mẫu nghề 9 mục, trải nghiệm, kế hoạch trở thành dữ liệu agent ghi dần từ hội thoại; "bài về nhà có hạn nộp" thành **việc hẹn** mềm, đầu buổi sau agent hỏi thăm.
- Không xưng "em/cô" liên tục: agent xưng "mình", gọi "bạn".
- Giữ cứng vài điều cốt lõi, còn lại linh hoạt: xem [ADR 0007](../decisions/0007-agent-dong-hanh-thay-state-machine.md).
