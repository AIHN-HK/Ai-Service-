# Prompts

Mọi câu chữ gửi tới LLM đều nằm trong thư mục này. Code chỉ chuẩn bị dữ liệu rồi render qua `app/utils/prompt_loader.py`.

- **File `.md`:** template Jinja2 chạy ở chế độ `StrictUndefined`, thiếu biến là lỗi. Đầu file liệt kê biến trong khối `{# … #}`.
- **File `.yaml`:** các câu ngắn theo khóa; mỗi giá trị là một template Jinja2.
- Sửa câu chữ ở đây, không cần đụng code. Sau khi sửa, chạy `python -m pytest tests/unit/test_prompts.py -q`: test này render mọi template với biến mẫu.

## `companion/`

```
companion/
├── ho_so.yaml              phiếu hồ sơ: định nghĩa dữ liệu, không phải prompt (xem dưới)
├── agent/                  agent chính (gpt-5.4-mini)
│   ├── system.md           lớp 1: vai trò, 5 bước, chuyển bước, cách nói chuyện, ranh giới, ví dụ
│   ├── steps/              lớp 2: chỉ thẻ của bước hiện tại được đưa vào
│   │   ├── 0_gioi_thieu.md  1_hieu_ban_than.md  2_hieu_nghe.md  3_hieu_truong.md
│   │   └── 4_trai_nghiem.md  5_ke_hoach.md  done.md
│   ├── briefing.md         lớp 3: bản tin dựng lại mỗi lượt (buổi, bước, hồ sơ, CÒN TRỐNG,
│   │                       Holland, rổ nghề, MỚI TRÊN WEB, việc hẹn, nhãn nhạy cảm)
│   └── welcome.md          câu chào cố định ở buổi đầu (cũng trả cho FE qua GET /journey)
├── guard/                  guard (gpt-5.4-nano)
│   ├── classify.md, classify_input.md   gắn nhãn binh_thuong / nhay_cam / nguy_hiem
│   └── crisis_reply.md     câu trả lời cố định khi nguy hiểm (111, 115)
├── recorder/               thư ký (gpt-5.4-mini)
│   ├── slots.md, slots_input.md         điền ô, bắt việc hẹn, tóm tắt cuốn chiếu
│   └── summary.md, summary_input.md     nén phần đầu buổi dài
├── shared/
│   ├── holland_result.md   kết quả Holland (tên nhóm trước, chữ cái trong ngoặc)
│   ├── profile_compact.md  hồ sơ dạng gọn
│   └── labels.yaml         nhãn trạng thái, khoảng nghỉ, câu "còn thiếu", tên biểu mẫu web
└── tools/
    ├── descriptions.yaml   mô tả tool gửi LLM
    ├── replies.yaml        câu trả lời ngắn của tool
    └── read_journey.md, read_forms.md, career_map_area.md, career_map_cluster.md,
        career_search.md, search_past_sessions.md, sources.md,
        knowledge_results.md, web_results.md                     kết quả tool nhiều dòng
```

Thứ tự ghép instructions của agent: `system.md` → thẻ bước → bản tin. `system.md` đứng đầu và không đổi giữa các lượt, nên được OpenAI cache.

## `ho_so.yaml`: phiếu hồ sơ

Code đọc cấu trúc từ file này (`app/services/companion/ho_so.py`). Thêm hay bớt ô, đổi nhãn, đổi ngưỡng đều làm ở đây.

| Khối | Nội dung |
|---|---|
| `buoc` | Tên các bước 0–6 |
| `o` | Các ô bước 1: `label`, `mo_ta` (thư ký đọc phần này để biết ghi gì), `kieu` (list/text), `toi_thieu`, `bat_buoc`, `ai_dien` |
| `o_nghe` | Ô thư ký điền cho từng nghề: `ly_do_chon`, `loi_the_voi_toi`, `kho_khan_voi_toi` |
| `bieu_mau_nghe` | Biểu mẫu nghề 11 mục (theo slide cô Hoa) |
| `quyet_dinh`, `smart` | Quyết định bước 4; các cột, nhóm gợi ý và nguồn lực của bảng SMART |
| `tieu_chi` | Ngưỡng "vững" của bước 2–5 |

Đổi khóa ô thì dữ liệu cũ trong Mongo dùng khóa cũ sẽ không còn hiện ra. Muốn giữ dữ liệu đó thì phải viết script chuyển đổi.

## Văn phong agent (2026-12-16)

`system.md`, mục "Cách nói chuyện":
- Mỗi lượt có 3 phần, thường 4–8 câu: đáp lại chi tiết học sinh kể → thêm một góc nhìn có ích → một câu hỏi dẫn dắt có gợi ý sẵn 2–3 hướng trả lời.
- Không dùng chữ cái nhóm Holland (C, S, E), luôn gọi bằng tên nhóm.

Độ dài và độ "bay" của câu trả lời còn phụ thuộc `agent_temperature` / `agent_reasoning_effort` trong `config/dev.yaml`.
