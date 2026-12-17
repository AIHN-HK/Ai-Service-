{#
Kết quả tool search_knowledge (kho tri thức Qdrant do ETL-Service nạp).
Biến: query; hits = [{title, content}]  đã xếp theo độ khớp, đã cắt độ dài.
#}
{% if hits %}
Tài liệu trong kho tri thức cho "{{ query }}" (xếp theo độ gần nghĩa, KHÔNG chắc đã đúng chủ đề).
Trước khi dùng, kiểm: các đoạn có nói đúng nghề hoặc chuyện đang hỏi không? Kho không có sổ tay riêng cho mọi nghề.
- Có: chỉ dùng đoạn thật sự liên quan, kể lại bằng lời đời thường; khi dẫn thì nhắc tên tài liệu.
  Điều tài liệu không nói thì đừng thêm.
- Không (đoạn nói về nghề khác, chung chung): đừng nói "theo kho/tài liệu"; tra tiếp search_web nếu cần thông tin
  thật, hoặc nói thật là mình chưa có tài liệu về nghề đó.
{% for h in hits %}

[{{ loop.index }}] {{ h.title or "Tài liệu không tên" }}
{{ h.content }}
{% endfor %}
{% else %}
Kho tri thức không có tài liệu nào khớp với "{{ query }}". Nếu cần thông tin cụ thể, mới (điểm chuẩn, học phí,
lương...) thì thử search_web; nếu không, nói thật là mình chưa có thông tin.
{% endif %}
