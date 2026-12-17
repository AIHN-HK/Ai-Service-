{#
Kết quả tool lookup_career_map theo nhóm Holland.
Biến: group (R/I/A/S/E/C), group_name, area = {ten, nhom: [{chu, ten, nghe: [{ten, ma}]}]}  (knowledge.career_map.area)
#}
Nhóm {{ group }} ({{ group_name }}) -> khối ngành: {{ area.ten }}. Các nhóm ngành và nghề (mã Holland):
{% for n in area.nhom %}
{{ n.chu }}. {{ n.ten }}: {% for c in n.nghe %}{{ c.ten }} ({{ c.ma }}){{ "; " if not loop.last else "" }}{% endfor +%}
{% endfor %}
(Chỉ dùng đúng các tên nghề ở trên. Nghề không có trong danh sách thì nói là bản đồ chưa có.)
