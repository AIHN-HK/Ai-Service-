{#
Kết quả tool lookup_career_map theo tên nghề.
Biến: name (tên agent hỏi), results = [{name, code, letter, cluster, area}]  (knowledge.career_map.search_careers),
similar = nghề gần tên nhất khi results rỗng (career_map.similar_careers).
#}
{% for x in results %}
- {{ x.name }} ({{ x.code }}): nhóm {{ x.letter }}. {{ x.cluster }}, khối {{ x.area }}
{% else %}
Bản đồ không có nghề tên '{{ name }}'.
{% if similar %}
Nghề gần nhất trên bản đồ:
{% for x in similar %}
- {{ x.name }} ({{ x.code }}): nhóm {{ x.letter }}. {{ x.cluster }}, khối {{ x.area }}
{% endfor %}
{% endif %}
Đừng tra tiếp tên khác. Hỏi bạn ấy: {% if similar %}chọn một nghề gần nhất ở trên{% else %}xem theo nhóm ngành trên bản đồ{% endif %},
hay vẫn giữ '{{ name }}'. Bạn ấy giữ tên mình thì update_career_basket vẫn thêm được (ghi là nghề ngoài bản đồ).
{% endfor %}
