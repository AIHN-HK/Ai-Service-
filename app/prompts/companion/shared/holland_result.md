{#
Kết quả trắc nghiệm Holland. Dùng trong agent/briefing.md (agent luôn thấy kết quả).
Biến: holland = {scores: [{group, name, score}] (xếp giảm dần), max_score, top3: [{group, name, description}],
                 special: None | "all_high" | "all_low" | "opposite"}  (knowledge.holland.result_data)
Ba trường hợp đặc biệt theo tài liệu quy trình hướng nghiệp.
#}
{% for d in holland.scores %}
- {{ d.name }} ({{ d.group }}): {{ d.score }}/{{ holland.max_score }}
{% endfor %}
Top 3: {% for t in holland.top3 %}{{ t.name }} ({{ t.group }}){{ ", " if not loop.last else "" }}{% endfor +%}
Mô tả top 3 (có thể đưa bạn ấy đọc và tự đánh giá mình giống bao nhiêu %):
{% for t in holland.top3 %}
  {{ t.name }}: {{ t.description }}
{% endfor %}
Khi nói với bạn ấy: gọi nhóm bằng tên (Nghiệp vụ, Xã hội...) kèm một câu đời thường nhóm đó thích làm gì; không nói chữ cái (C, S, E), không đọc điểm số trừ khi bạn ấy hỏi.
{% if holland.special == "all_high" %}
Trường hợp đặc biệt: Cả 6 nhóm đều cao: bạn ấy có khả năng ở nhiều lĩnh vực; duyệt nghề lần lượt từ nhóm cao nhất xuống.
{% elif holland.special == "all_low" %}
Trường hợp đặc biệt: Cả 6 nhóm đều thấp: bạn ấy chưa hiểu rõ mình; cần tham gia hoạt động, trải nghiệm trước khi chọn nghề.
{% elif holland.special == "opposite" %}
Trường hợp đặc biệt: Hai nhóm cao nhất đối lập nhau: tìm nghề giao thoa giữa hai nhóm; giải thích mâu thuẫn bên trong bạn ấy.
{% endif %}
