# 0007 — AI-Service: một agent đồng hành tự dẫn dắt, bỏ state machine và slot

- **Ngày:** 2026-12-14
- **Trạng thái:** Thay thế một phần bởi [ADR 0014](0014-agent-5-buoc-o-ho-so-3-lop-prompt.md) (2026-12-16): agent vẫn tự dẫn dắt hội thoại, nhưng có bước `current_step` và ô hồ sơ định sẵn. Trước đó: thay thế mục 1 và 4 của [rebuild-roadmap](../backlog/rebuild-roadmap.md).

## Bối cảnh
- V1 dùng state machine 5 State: LLM tự ghi cờ để chuyển bước, bảng chuyển chỉ đi tiến. Hệ quả: kẹt (`career_verified` không bao giờ đạt), ngõ cụt, "cứng" chỉ là lời dặn trong prompt ([review](../reviews/2026-12-08_v1-luong-nghiep-vu.md)).
- Prototype thứ hai (2026-12-14, nay ở `archive/prototype_slot/`): 21 slot, code tính bước từ slot, mỗi lượt trích xuất trước rồi ra lệnh "trọng tâm lượt này" ở cuối prompt. Chốt chặn giữ đúng qua 7 lần chạy, nhưng hội thoại **vụn và rập khuôn**: agent nhảy chủ đề theo lệnh của code, mở câu bằng "Thật tuyệt khi…", phải dặn ở cuối prompt mới giữ được gpt-4o-mini.
- Người dùng: đồ án tốt nghiệp được chấm ở **kỹ thuật xử lý**, không phải độ đa năng; hội thoại phải linh hoạt mà vẫn dẫn dắt được.

## Quyết định
**Một agent (model mạnh) tự dẫn dắt hội thoại.** Code không chỉ định câu hỏi từng lượt; code giữ ba thứ:
1. **Bộ nhớ 3 tầng:** tin nhắn buổi hiện tại (nguyên văn); các buổi cũ (agent tự tìm bằng tool `tim_trong_buoi_cu`); hồ sơ hướng nghiệp (sự kiện có trích dẫn nguyên văn, giả thuyết Holland, rổ nghề, 6 mốc, việc hẹn).
2. **Chốt chặn đặt trong tool:** tool từ chối kèm lý do ("CHƯA MỞ: …"), agent đọc lý do rồi tự nói cho tự nhiên. Có lối mở sớm có điều kiện và được ghi nhật ký.
3. **Việc nền sau lượt:** người ghi chép (sự kiện + tóm tắt cuốn chiếu + việc hẹn đã xong), người chấm 6 mốc, nén buổi dài. LLM đề xuất, code kiểm (trích dẫn phải có thật trong lời học sinh; mốc bị chặn trên bởi dữ liệu đếm được; mốc không bị hạ).

Agent chỉ nhận **bản tin hành trình** do code dựng (mốc nào vững/mỏng, còn thiếu gì ở mốc đang đi, rổ nghề, việc hẹn, tóm tắt buổi trước), không nhận lệnh từng lượt. Chỉ khi 2 buổi liền không tiến, bản tin thêm một dòng gợi ý.

**Cốt lõi nghiệp vụ giữ cứng** (còn lại để agent linh hoạt):

| Điều | Giữ bằng |
|---|---|
| Hiểu bản thân trước, kết quả Holland sau; agent đoán trước rồi mới so | `xem_ket_qua_holland` từ chối khi chưa có giả thuyết hoặc mốc 1 chưa vững. Mở sớm chỉ khi đã bị từ chối ở lượt trước và học sinh vẫn muốn. `ghi_gia_thuyet_holland` khóa sau khi xem |
| Không áp đặt nghề; tên nghề chỉ từ Bản đồ ACT | `tra_ban_do_nghe` trả dữ liệu thật, chỉ mở ở lượt sau lượt xem kết quả; `cap_nhat_ro_nghe` chỉ sau khi mở bản đồ, tối đa 5, tên ngoài bản đồ bị gắn cờ |
| Học sinh tự tìm hiểu; không viết kế hoạch hộ | Instructions + tool `nguon_tu_tim_hieu` |
| Trải nghiệm thật 1–2 ngày; kế hoạch có thời gian và người hỗ trợ | Tiêu chí mốc 5, 6 |
| Gia đình phản đối: trung lập | Instructions |

## Lý do
- "Cứng" thật nằm ở **dữ liệu agent được thấy và tool được gọi**, không ở lời dặn; agent không phải tự giữ trạng thái nên không kẹt.
- Bỏ lệnh từng lượt thì hội thoại đi sâu theo chuyện học sinh kể, không bị cắt vụn.
- Đo được, minh họa được khi bảo vệ: nhật ký từ chối/mở khóa, mốc theo thời gian, trích dẫn nguồn của từng sự kiện.

## Hệ quả
- Cần model mạnh hơn gpt-4o-mini cho agent (hiện `gpt-5.4-mini`, reasoning effort low).
- Việc nền tốn thêm token (~40% so với agent) nhưng không nằm trên đường trả lời.
- Thiết kế chi tiết: [ai-service-agent-dong-hanh.md](../architecture/ai-service-agent-dong-hanh.md).
