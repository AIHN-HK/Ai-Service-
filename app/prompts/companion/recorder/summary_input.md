{#
Đầu vào của agent nén phần đầu buổi.
Biến: previous ("" nếu chưa nén lần nào), messages = [{role: "student" | "agent", content}].
#}
TÓM TẮT CŨ: {{ previous or "(không)" }}

ĐOẠN CẦN TÓM:
{% for m in messages %}
{{ "Học sinh" if m.role == "student" else "Người đồng hành" }}: {{ m.content }}
{% endfor %}
