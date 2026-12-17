{#
Hồ sơ gọn cho thư ký (recorder/slots_input.md).
Biến: profile = [{key, label, entries: [{text, edited}]}]  ô bước 1 có dữ liệu (briefing.profile_view)
      basket = [{name, ly_do_chon, loi_the, kho_khan}]
#}
{% for o in profile %}
- {{ o.key }} ({{ o.label }}): {% for i in o.entries %}{{ i.text }}{{ " [học sinh tự sửa]" if i.edited else "" }}{{ "; " if not loop.last else "" }}{% endfor +%}
{% else %}
(chưa có ô nào)
{% endfor %}
RỔ NGHỀ:
{% for n in basket %}
- {{ n.name }}: lý do chọn: {{ n.ly_do_chon or "-" }}; lợi thế: {{ n.loi_the or "-" }}; khó khăn: {{ n.kho_khan or "-" }}
{% else %}
(trống)
{% endfor %}
