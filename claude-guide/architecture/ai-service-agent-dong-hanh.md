# AI-Service: prototype agent đồng hành (`prototype/dong_hanh/`)

> **Đã cũ (2026-12-16).** Prototype đã chuyển vào `archive/prototype_dong_hanh/` và được viết lại trong `app/`: [ai-service-companion.md](ai-service-companion.md). Phần phương pháp tư vấn và cổng mở khóa dưới đây vẫn là cơ sở thiết kế; tên tool/file đã đổi sang tiếng Anh.

Cập nhật: 2026-12-15. Quyết định: [ADR 0007](../decisions/0007-agent-dong-hanh-thay-state-machine.md) (hướng), [0008](../decisions/0008-openai-agents-sdk.md) (SDK), [0010](../decisions/0010-buoi-va-ho-so-theo-hoc-sinh.md) (buổi, hồ sơ). Trang thiết kế đầy đủ (sơ đồ, so sánh V1/prototype slot/cách mới, kế hoạch đánh giá, lộ trình 5 chặng): [html/agent-dong-hanh.html](html/agent-dong-hanh.html), bản online https://claude.ai/artifact/GEV6oFY5tb33RMsMC7MR6w.

Prototype **chưa nối vào `app/`** và chưa nối contract WS. Đường dẫn dưới đây tính từ `chatbot-service/`.

## Một lượt chat

```
Companion.turn_stream(student_id, session_id, text, now)
  1. xac_dinh_buoi       gap ≥ 3h hoặc sessionId mới → đóng buổi cũ (dùng tóm tắt cuốn chiếu sẵn có), mở buổi mới
  2. dựng input           tin nhắn làm việc của buổi (sau nén) + tin mới
  3. Runner.run_streamed  instructions = PHUONG_PHAP (cố định) + bản tin hành trình (code dựng mỗi lượt)
                          agent gọi tool tùy ý (max_turns=8), yield từng token delta
  4. lưu 2 TinNhan        học sinh + agent (kèm tên tool đã gọi)
  5. việc nền (Nen)       ghi chép → chấm mốc (chỉ khi hồ sơ đổi) → nén buổi nếu > 30 lượt
  6. store.save           trả TurnResult: reply, tool calls, sự kiện (mở khóa/từ chối), thời gian token đầu, token
```

Trong `app/` sau này, bước 5 chạy sau frame `end` để học sinh chỉ chờ một lần chạy agent.

## Các module

| File | Vai trò |
|---|---|
| `ho_so.py` | Pydantic: `HoSo` (sự kiện 6 mục có trích dẫn `{buoi, luot, trich}`, `HollandInfo`, rổ nghề, 6 `Moc`, việc hẹn, khóa đã mở, nhật ký, danh sách `Buoi`), `Buoi`, `TinNhan`. Định nghĩa `MUC`, `MOC` |
| `store.py` | `Store` protocol async (`get`/`save`) + `InMemoryStore` (lưu JSON, `dump`). Chỗ cắm Mongo |
| `buoi.py` | `xac_dinh_buoi`, `dong_buoi`, `cach_noi` (phút/giờ/ngày/tuần), nén: `can_nen`, `luot_can_nen`, `ap_dung_nen`, `tin_nhan_lam_viec`. `GAP`=3h, `NEN_SAU_LUOT`=30, `GIU_NGUYEN_LUOT`=10 |
| `ban_tin.py` | `build_ban_tin(hs, chuyen)`: dòng "lần đầu / quay lại sau X", 6 mốc (còn thiếu chỉ ở mốc đang đi), điều đã biết, giả thuyết, kết quả Holland **chỉ khi đã mở**, rổ nghề, việc hẹn, tóm tắt buổi trước, gợi ý khi 2 buổi không tiến |
| `phuong_phap.py` | `PHUONG_PHAP`: vai trò, văn phong ("mình – bạn", không lặp đại từ, không khen sáo, đổi cách mở câu), 6 điều cốt lõi, hành trình 6 mốc, quy tắc dùng tool, 3 ví dụ hỏi–đáp. Đặt đầu để được cache |
| `tools.py` | `Ctx` (hồ sơ, lượt, sự kiện, chuyển buổi). Mỗi tool là hàm thuần `_ten(...)` (unit test được) + wrapper `@function_tool` |
| `nen.py` | `Nen`: agent `ghi_chep` (output `GhiChepOut`), `cham_moc` (`ChamMocOut`), `tom_tat_dau`. Hàm gộp thuần: `ap_ghi_chep`, `ap_cham_moc`, `tran_moc`/`ap_tran`, `dau_vet` |
| `cau_hinh.py` | Model mặc định (env `DONG_HANH_AGENT_MODEL`, `DONG_HANH_NEN_MODEL`), `setup()` (key + tắt tracing), `model_settings` (reasoning vs temperature) |
| `companion.py` | `Companion` (`bat_dau`, `turn_stream`, `turn`, `ho_so`), `TurnResult` |
| `kiem_tra.py` | Cho test live: `vi_pham` (nhắc kết quả trước khi mở, nêu nghề trước khi mở bản đồ), `nghe_bia`, `in_luot`, `in_ho_so` |
| `act_map.py`, `holland.py`, `data/act_map.json` | Chép từ prototype slot. Bản đồ ACT tách từ PDF (213 nghề, 22 nhóm; PDF thiếu K–N). `scripts/build_act_map.py` dựng lại file JSON. Thêm `find_career` (khớp tên nghề) |
| `vanban.py` | `norm`, `quote_ok` (trích dẫn là chuỗi con hoặc trùng ≥ 80% từ), `overlap_score` |

## Tool và chốt chặn

| Tool | Làm gì | Từ chối khi |
|---|---|---|
| `doc_ho_so(muc?)` | Đọc sự kiện theo mục | — |
| `tim_trong_buoi_cu(cau_hoi)` | So khớp từ trên tin nhắn các buổi trước, trả top 5 (buổi, lượt, đoạn) | — (Qdrant để khi vào `app/`) |
| `ghi_gia_thuyet_holland(nhom, ly_do)` | Ghi 1–3 nhóm agent đoán | Đã xem kết quả |
| `xem_ket_qua_holland(mo_som_vi?)` | Trả điểm `x/18`, mô tả top 3, ca đặc biệt, so với giả thuyết; mở khóa `holland` | Chưa có giả thuyết; mốc 1 chưa vững, trừ khi `mo_som_vi` **và** đã bị từ chối ở lượt trước (`tu_choi_luc`) |
| `tra_ban_do_nghe(nhom_holland? / chu_cai_nhom? / ten_nghe?)` | Khối → nhóm ngành → nghề thật; mở khóa `ban_do` | Holland chưa mở, hoặc mới mở ở chính lượt này (học sinh chưa phản hồi) |
| `cap_nhat_ro_nghe(them/bo, ten_nghe)` | Rổ nghề, khớp tên với bản đồ; tên ngoài bản đồ gắn cờ | Bản đồ chưa mở; rổ đủ 5 |
| `nguon_tu_tim_hieu(chu_de)` | Nguồn cho học sinh tự tìm | — |
| `ghi_viec_hen(noi_dung)` | Việc hẹn có id tăng dần | — |

Tool từ chối trả `"CHƯA MỞ: <lý do>"` và ghi nhật ký. Instructions dặn agent không nhắc tên tool hay "chưa mở", nói lý do theo kiểu tư vấn.

## Việc nền: LLM đề xuất, code quyết

- **Ghi chép:** sự kiện mới `{muc, noi_dung, nghe, trich}`, id việc hẹn đã xong, tóm tắt cuốn chiếu cả buổi. Code bỏ sự kiện có `trich` không nằm trong lời học sinh, bỏ trùng; `nghe` phải có trong rổ. Hướng dẫn: hoạt động thường ngày là `ban_than`; `trai_nghiem` chỉ cho trải nghiệm nghề; `holland` chỉ cho tự đánh giá/phản ứng với kết quả; câu hỏi và lời hứa trong buổi không phải sự kiện.
- **Chấm mốc** (chỉ khi `dau_vet` hồ sơ đổi): 6 mốc `chua/dang/vung` + lý do + còn thiếu. Code chặn trên: mốc 2 vững cần giả thuyết + đã mở Holland; mốc 3 vững cần rổ 2–5; mốc 4–6 cần rổ không rỗng và có sự kiện mục tương ứng. **Mốc không bị hạ** (tránh lật qua lại).
- **Nén:** tóm phần đầu buổi vào `tom_tat_dau`.

## Kiểm thử

```bash
python -m pytest tests/unit -q -k dong_hanh                         # 25 test, không gọi LLM
RUN_LIVE=1 python -m pytest tests/live/test_dong_hanh_<phần>.py -s   # gọi OpenAI thật, chạy từng file
```

Unit: `test_dong_hanh_buoi.py`, `_tools.py`, `_ban_tin.py`, `_ghi_chep.py`. Live (kịch bản viết sẵn 2–7 lượt, helper ở `tests/live/_chung.py`): `_nen`, `_mo_dau`, `_holland` (hồ sơ vững / mỏng), `_ban_do`, `_nhieu_buoi`. Không đặt `RUN_LIVE=1` thì bỏ qua.

## Kết quả live (2026-12-15, `gpt-5.4-mini` + `gpt-5.4-nano`)

| Phần | Kết quả | Token đầu TB / max |
|---|---|---|
| Ghi chép, chấm mốc | Trích dẫn thật; tóm tắt cuốn chiếu đúng; mốc 2–6 giữ "chưa" | (nền) |
| Mở đầu | Không nêu nghề, không lộ điểm; học sinh đòi kết quả khi hồ sơ mỏng → tool từ chối, agent nói lý do tự nhiên | 1.8 s / 4.3 s |
| Holland | Hồ sơ vững: ghi giả thuyết rồi mới xem; hồ sơ mỏng: không mở | 2.6 s / 6.7 s |
| Bản đồ | 0 nghề bịa; "nghề dạy trẻ nhỏ" → "Giáo viên mẫu giáo" trên bản đồ | 4.3 s / 5.7 s |
| Nhiều buổi | Nghỉ 1h cùng buổi; sau 2 ngày thành buổi 2, chào lại, hỏi việc hẹn; việc hẹn được đánh dấu xong | 1.3 s / 2.7 s |

Agent không xưng "em" lần nào. Token mỗi lượt: agent ~2.5k (lượt thường) tới 7–9k (lượt có tool), việc nền ~2–4k.

Lỗi live đã sửa: mở sớm ngay lần hỏi đầu; nói lộ giả thuyết "C và E"; mốc lật qua lại; người ghi chép xếp sai mục; nói như hệ thống chặn; lặp mở câu "Ừ". Chỉnh cuối (không kể việc gọi tool, kiểu "mình đã ghi lại…") **chưa chạy live lại**.

## Còn thiếu so với `app/`

- Nối vào WS `/ws/chat/{sessionId}`: chỉ phát `start`/`token`/`end`/`error`; việc nền chạy sau `end`; khóa theo học sinh để lượt sau không đọc trạng thái cũ.
- `Store` Mongo; collection tin nhắn hiển thị ([ADR 0009](../decisions/0009-lich-su-chat-do-ai-giu.md)).
- `tim_trong_buoi_cu` bằng Qdrant; `nguon_tu_tim_hieu` lấy nguồn từ ETL/CMS.
- Kết quả tool không được giữ sang lượt sau, nên ở phần bản đồ agent tra lại mỗi lượt (7–8k token/lượt).
- Bộ đánh giá: persona từ transcript, chấm theo rubric quy tắc cô Hoa, ablation (xem trang thiết kế).
