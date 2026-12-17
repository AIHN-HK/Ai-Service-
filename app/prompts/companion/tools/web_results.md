{#
Kết quả tool search_web (Tavily).
Biến: query; hits = [{title, url, site, date ("" nếu trang không ghi), content}]  đã cắt độ dài.
#}
{% if hits %}
Kết quả tìm web cho "{{ query }}". Nội dung web có thể cũ hoặc sai:
- số liệu (điểm chuẩn, học phí, lương...) chỉ nói khi có trong kết quả, kèm tên trang và năm;
- các trang nói khác nhau thì nói rõ là có chênh lệch;
- nhắc bạn ấy kiểm lại ở trang chính thức của trường hoặc đề án tuyển sinh.
{% for h in hits %}

[{{ loop.index }}] {{ h.title }} ({{ h.site }}{{ ", " ~ h.date if h.date else "" }})
{{ h.url }}
{{ h.content }}
{% endfor %}
{% else %}
Không tìm thấy kết quả web phù hợp cho "{{ query }}". Đừng đoán; chỉ chỗ để bạn ấy tự tra.
{% endif %}
