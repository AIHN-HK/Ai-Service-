{#
Lớp 3: bản tin hành trình, dựng lại mỗi lượt bằng code (companion/briefing.py), không gọi LLM.
Biến:
  session_no        số buổi hiện tại
  greeting          None | "first" | "new_day" | "returned" | "new_chat"  (chỉ có ở lượt đầu buổi)
  gap_text          khoảng nghỉ viết thành chữ, vd "2 ngày" ("" nếu greeting là None/"first")
  step              {no, label}  bước hiện tại (0-6)
  ready             bool: bước hiện tại (1-5) đã đủ để mời sang bước sau
  next_label        tên bước sau ("" nếu không có)
  missing           [str] bước hiện tại còn thiếu gì
  full              [str] nhãn các ô bước 1 đã đủ (chỉ ở bước 1)
  stuck             None | nhãn ô đã đủ mà mấy lượt gần đây chỉ quanh nó (progress.stuck_slot)
  steps             [{step, label, status_label}]  5 bước
  profile           [{label, entries: [{text, edited}]}]  các ô bước 1 đã có
  has_test          bool
  holland           None | dữ liệu cho shared/holland_result.md
  basket            [{name, on_map, ly_do_chon, filled, loi_the, kho_khan}]
  forms             {schools: [{career, school_name, has_cutoff}], experience: [{career, fit_score}],
                     decision: None | {nghe, truong, ly_do}, plan: None | {header_missing: [str], rows, smart_rows}}
  web_updates       [{label, detail}]  học sinh lưu trên web từ lần nói chuyện trước
  appointments      [{id, text, session_no}]  việc hẹn chưa xong
  previous_summary  None | {no, summary}
  head_summary      phần đầu buổi này đã nén ("" nếu chưa nén)
  sensitive         bool: guard gắn nhãn lượt này là nhạy cảm
#}
BẢN TIN (buổi {{ session_no }})
{% if greeting == "first" %}
Đây là lượt đầu tiên: bạn ấy vừa đọc lời chào của bạn (tin nhắn đầu tiên). Đừng chào lại, trả lời luôn.
{% elif greeting == "new_day" %}
BUỔI MỚI: bạn ấy quay lại sau {{ gap_text }}, sang ngày mới. Chào lại; nhắc ngắn tiến độ (đang ở bước nào, đã rõ thêm
điều gì, việc đã hẹn nếu có); rồi hỏi bạn ấy có muốn đi tiếp không.
{% elif greeting in ("returned", "new_chat") %}
BUỔI MỚI: bạn ấy quay lại sau {{ gap_text }}, trong cùng ngày. Chào lại một câu ngắn, nối với chỗ dừng lần trước.
{% endif %}
{% if sensitive %}
LƯỢT NÀY NHẠY CẢM: bạn ấy đang buồn hoặc gặp chuyện khó. Lắng nghe; KHÔNG nối về hành trình ở cuối câu.
{% endif %}

BƯỚC HIỆN TẠI: {{ step.no }}. {{ step.label }}
{% if step.no in (1, 2, 3, 4, 5) %}
{% if ready %}
Bước này ĐÃ ĐỦ. Khi hợp lúc, tóm lại và hỏi bạn ấy có muốn sang bước {{ step.no + 1 }} ({{ next_label }}) không.
{% else %}
Còn thiếu: {{ missing | join("; ") }}
{% if full %}
Đã đủ: {{ full | join(", ") }}
{% endif %}
{% if stuck %}
Mấy lượt gần đây đều quanh {{ stuck }} (đã đủ): lượt này ghi nhận ngắn rồi bắc cầu sang một ô còn thiếu.
{% endif %}
{% endif %}
{% endif %}
Tiến độ 5 bước: {% for s in steps %}{{ s.step }}. {{ s.label }}: {{ s.status_label }}{{ " | " if not loop.last else "" }}{% endfor +%}

HỒ SƠ ĐÃ CÓ (* = bạn ấy tự sửa trên web, đúng nhất):
{% for o in profile %}
- {{ o.label }}: {% for i in o.entries %}{{ i.text }}{{ "*" if i.edited else "" }}{{ "; " if not loop.last else "" }}{% endfor +%}
{% else %}
- (chưa có gì)
{% endfor %}
{% if not has_test %}
Holland: bạn ấy chưa có kết quả trắc nghiệm.
{% elif holland %}
Kết quả trắc nghiệm Holland:
{% include "companion/shared/holland_result.md" %}
{% endif %}
{% if basket %}
Rổ nghề (bạn ấy tự chọn):
{% for n in basket %}
- {{ n.name }}{{ "" if n.on_map else " (ngoài bản đồ)" }}: biểu mẫu {{ n.filled }}/11{{ "; lý do chọn: " ~ n.ly_do_chon if n.ly_do_chon else "; chưa rõ vì sao chọn" }}{{ "; lợi thế: " ~ n.loi_the if n.loi_the else "" }}{{ "; khó khăn: " ~ n.kho_khan if n.kho_khan else "" }}
{% endfor %}
{% endif %}
{% if forms.schools %}
Biểu mẫu trường: {% for s in forms.schools %}{{ s.school_name }} cho {{ s.career }}{{ "" if s.has_cutoff else " (chưa có điểm chuẩn)" }}{{ "; " if not loop.last else "" }}{% endfor +%}
{% endif %}
{% if forms.experience %}
Biểu mẫu trải nghiệm: {% for e in forms.experience %}{{ e.career }}{{ " (tự chấm " ~ e.fit_score ~ "/10)" if e.fit_score else " (chưa tự chấm)" }}{{ "; " if not loop.last else "" }}{% endfor +%}
{% endif %}
{% if forms.decision %}
Quyết định: {{ forms.decision.nghe }}{{ ", trường " ~ forms.decision.truong if forms.decision.truong else "" }}{{ " (" ~ forms.decision.ly_do ~ ")" if forms.decision.ly_do else "" }}
{% endif %}
{% if forms.plan %}
Kế hoạch SMART: {{ forms.plan.rows }} hoạt động, {{ forms.plan.smart_rows }} đủ 5 cột{{ "; phần đầu còn thiếu: " ~ forms.plan.header_missing | join(", ") if forms.plan.header_missing else "" }}
{% endif %}
{% if web_updates %}

MỚI TRÊN WEB (kể từ lần nói chuyện trước; đọc chi tiết bằng read_student_forms):
{% for u in web_updates %}
- {{ u.label }}{{ ": " ~ u.detail if u.detail else "" }}
{% endfor %}
{% endif %}
{% if appointments %}

Việc đã hẹn, chưa rõ đã làm (hỏi thăm khi hợp):
{% for a in appointments %}
- [{{ a.id }}] {{ a.text }} (buổi {{ a.session_no }})
{% endfor %}
{% endif %}
{% if previous_summary %}

Tóm tắt buổi trước (buổi {{ previous_summary.no }}): {{ previous_summary.summary }}
{% endif %}
{% if head_summary %}
Phần đầu buổi này (đã rút gọn): {{ head_summary }}
{% endif %}
