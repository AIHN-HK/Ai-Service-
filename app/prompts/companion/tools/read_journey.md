{#
Kết quả tool read_journey.
Biến: step = {no, label}
      slots = [{label, entries: [{text, quote, source, edited, session_no, turn}]}]  ô bước 1 có dữ liệu
      basket = [{name, on_map, by_student, ly_do_chon, loi_the, kho_khan}]
      decision = None | {nghe, truong, ly_do}
#}
Bước hiện tại: {{ step.no }}. {{ step.label }}
{% for o in slots %}
## {{ o.label }}
{% for i in o.entries %}
- {{ i.text }}{% if i.quote %} ({{ "buổi " ~ i.session_no ~ ", lượt " ~ i.turn ~ ": " if i.session_no else "" }}"{{ i.quote }}"){% endif %}{{ " (bạn ấy tự ghi/sửa trên trang Hành trình)" if i.edited or i.source == "student" else "" }}
{% endfor %}
{% else %}
Chưa ghi gì về bản thân bạn ấy.
{% endfor %}
{% if basket %}
## Rổ nghề
{% for n in basket %}
- {{ n.name }}{{ "" if n.on_map else " (ngoài bản đồ)" }}{{ " (bạn ấy tự thêm trên trang)" if n.by_student else "" }}: lý do chọn: {{ n.ly_do_chon or "-" }}; lợi thế: {{ n.loi_the or "-" }}; khó khăn: {{ n.kho_khan or "-" }}
{% endfor %}
{% endif %}
{% if decision %}
## Quyết định
{{ decision.nghe }}{{ ", trường " ~ decision.truong if decision.truong else "" }}{{ " (" ~ decision.ly_do ~ ")" if decision.ly_do else "" }}
{% endif %}
