{#
Kết quả tool lookup_career_map theo chữ cái nhóm ngành.
Biến: area = {ten}, cluster = {chu, ten, nghe: [{ten, ma}]}  (knowledge.career_map.cluster)
#}
Nhóm ngành {{ cluster.chu }}. {{ cluster.ten }} (khối {{ area.ten }}). Các nghề (mã Holland):
{% for c in cluster.nghe %}
- {{ c.ten }} ({{ c.ma }})
{% endfor %}
