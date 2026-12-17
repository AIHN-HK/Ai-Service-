# Session 008: Backend nối với AI-Service mới, trắc nghiệm 5 mốc, một bài mỗi học sinh

- **Thời gian:** 2026-12-17. Chạy song song với session 006 (agent) và một session sửa ETL; session này chỉ làm Backend.
- **Service:**
  - Backend (`Backend/`): sửa code, người dùng yêu cầu. Nhánh `feat/hanh-trinh-ai-service` tách từ `main` = `d8a9fdc`, 5 commit, **chưa push, chưa PR**;
  - AI-Service: chỉ chạy (compose trong WSL) để test thật, không sửa;
  - Frontend: chỉ đọc (contract socket, lịch sử chat, trang kết quả).
- **Mục tiêu:** làm phần Backend trong [việc BE/FE](../backlog/2026-12-16_viec-be-fe.md): gửi `user_id`, proxy Hành trình, lịch sử chat từ AI; cùng lúc chốt và làm cách chấm trắc nghiệm, luật làm test, số cuộc chat.
- **Chi tiết kỹ thuật** nằm trong repo Backend: `Backend/doc/hanh-trinh-ai-service.md`. File này chỉ ghi tổng quan và quyết định.

## Việc đã làm

### 1. Đọc Backend, chốt các câu còn mở
- `git pull` Backend: `main` lên `d8a9fdc` (bộ 36 câu, `attemptNumber`, xóa mục tiêu).
- Người dùng chốt, sau khi Claude phân tích từng vấn đề:
  - **Mỗi học sinh 1 bài trắc nghiệm.** "mỗi lần chỉ đc có 1 lịch sử test thôi muốn làm lại thì xóa journey đi"; nút xóa **do học sinh tự bấm** → [ADR 0021](../decisions/0021-trac-nghiem-5-moc-mot-bai.md).
  - **Chấm 5 mốc** theo file nghiệp vụ `Câu hỏi.xlsx`: Rất không thích 0 … Rất thích 4, "Không rõ" không tính. Giữ **36 câu** hiện có (Claude đã đối chiếu: cả 36 câu đều nằm trong 50 câu của file xlsx).
  - **Một khung chat cho mỗi học sinh** (C9), không có nút xóa một cuộc chat (C8) → [ADR 0022](../decisions/0022-mot-khung-chat-moi-hoc-sinh.md).
  - Khách không làm trắc nghiệm (đã chốt ở [ADR 0016](../decisions/0016-luong-web-dang-nhap-test-truoc-chat.md)): gỡ hẳn module ở Backend.
  - Lịch sử chat tải từng trang (30–50 tin), kéo lên xem tin cũ; Frontend gọi `GET /journey` mỗi khi mở tab Hành trình.
- Hỏi về việc nhiều phiên Claude phối hợp: có `ListAgents` / `SendMessage`. Không nhắn cho session khác vì việc không chồng nhau.

### 2. Code Backend (4 commit `feat`, 1 commit `docs`)
- **`feat(assessment)`**: `POST /answer/submit` nhận `{questionId, value: 0..4 | null}`, bỏ `submit-v2`. Điểm nhóm = `round(tổng / (số câu đã trả lời × 4) × 100)`. `analyzeRiasec` theo %: mọi nhóm ≥ 2/3 là `ALL_HIGH`, ≤ 1/3 là `ALL_LOW` (khớp `special_case` bên AI). Migration `Answer.answerValue` và `ChatSession.attemptId` cho phép null.
- **`feat(journey)`**: module `journey/` chuyển tiếp `/api/v1/journey/*` sang AI-Service (`user-{userId}` lấy từ JWT, header `X-Internal-Key`), giữ mã 404/409/422/423, lỗi khác thành 503. Chưa có bài hoàn thành → 403. Cấu hình `AI_HTTP_URL`, `AI_HTTP_TIMEOUT_MS`, `INTERNAL_API_KEY`.
- **`feat(test-session)`**: tạo bài thứ hai → 409 `ASSESSMENT_ALREADY_COMPLETED`, đang có nháp thì trả nháp. `DELETE /test-session/mine` xóa bên AI trước rồi mới xóa Postgres. Xóa tài khoản cũng xóa bên AI trước. Gỡ `guest-assessment`.
- **`feat(chat)`**: frame `{sessionId, user_id, message, profile_json: {}, test_json + max_score: 100}`, bỏ `history` và `career_context`. Mỗi lần kết nối mở lại cùng một `ChatSession`. Backend thôi ghi `ChatMessage`, bỏ `send_message`, `DELETE /chat/sessions/:id`, job xóa sau 180 ngày. Route chat cũ đọc tin từ AI để Frontend hiện tại không hỏng.
- **Token rỗng vẫn chuyển lên Frontend** (khác đề xuất cũ "Backend bỏ qua"): Frontend đặt lại bộ đếm 35 s nhờ token này (`advisor.socket.ts`); lọc ở Backend thì lượt có gọi tool lâu sẽ bị Frontend tự cắt. Frontend chỉ cần không vẽ token rỗng.
- **`docs`**: `Backend/doc/hanh-trinh-ai-service.md` (chi tiết), README Backend (bỏ luồng khách và `submit-v2`, thêm Hành trình, cấu hình, mục chạy cùng AI-Service).

### 3. Kiểm tra
- `pnpm run check`: 41 suite, **331 test** pass (trước 310), build thành công.
  - Lỗi gặp: Python trên Windows ghi file CRLF, prettier báo 3 718 lỗi. Đổi về LF bằng `sed -i 's/\r$//'`. Lần sau ghi file bằng `newline=''`.
- **Chạy thật** (Backend trong compose ở WSL, nối vào mạng `chatbot-service_chatbot_network`, gọi OpenAI thật): khóa trước khi làm test, bài nháp, 409 bài thứ hai, điểm % đúng tính tay, `/journey` qua Backend, một khung chat, lượt chat thật, AI lưu dưới `user-{id}`, sửa ô và 409 revision cũ, "Làm lại từ đầu" xóa sạch cả Postgres lẫn Mongo. Tất cả đạt.
- **Độ trễ:** Backend cộng thêm khoảng 6 ms mỗi request REST (`/journey` 5 → 11 ms) và vài chục ms mỗi lượt chat. Chữ đầu tiên 2,4–4,9 s, cả lượt 3,6–6,0 s, gần như toàn bộ là thời gian AI gọi OpenAI. Chưa đo tải đồng thời và lượt có tra cứu.

### 4. Tài liệu ở gốc Workspace
- `FE-HANDOFF.md`: C7/C8/C9 đã chốt; màn làm bài 6 lựa chọn; kết quả theo %; nút "Làm lại từ đầu" (423, 503); một khung chat có dòng phân cách buổi, đọc `/journey/messages`; bảng mã lỗi `/journey`.
- `VIEC-CAN-QUYET.md`: đánh dấu C7, C7b (cách chấm), C8, C9.

## Trạng thái cuối session
- Backend: nhánh `feat/hanh-trinh-ai-service`, 5 commit trên `d8a9fdc`, **chưa push**. Stack thử đã tắt, dữ liệu thử đã xóa.
- AI-Service không đổi; `tests/unit` vẫn 171 pass.
- Contract Backend → AI đổi (có `user_id`, bỏ `history`, `test_json` theo %): đã cập nhật [system-overview](../architecture/system-overview.md) và [backend-holland](../architecture/backend-holland.md).

## Việc buổi sau
1. **Push nhánh Backend, mở PR** khi người dùng bảo.
2. **Frontend phải đổi cùng lúc merge:** màn làm bài 6 lựa chọn, body `value`; `result.model.ts` đang báo lỗi khi `answerValue` khác 0/1; nút "Làm lại từ đầu"; một khung chat đọc `/journey/messages` (`FE-HANDOFF.md` mục 4.2, 4.5).
3. Đặt `INTERNAL_API_KEY` giống nhau ở Backend và AI-Service trước khi lên môi trường thật (AI đang chạy `APP_ENV=dev`).
4. DB có bài thang Có/Không cũ: xóa rồi seed lại.
5. Khi Frontend đã chuyển: bỏ route chat cũ và bảng `ChatMessage`; gỡ gợi ý nghề, hồ sơ kỹ năng, lộ trình (P2 trong [việc BE/FE](../backlog/2026-12-16_viec-be-fe.md)).
6. Nếu cần: đo tải đồng thời (10–20 học sinh chat cùng lúc).
