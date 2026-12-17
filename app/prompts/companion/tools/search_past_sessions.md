{#
Kết quả tool search_past_sessions.
Biến: results = [{session_no, turn, role: "student" | "agent", content}]  đã xếp theo độ khớp, đã cắt độ dài.
#}
{% for r in results %}
- buổi {{ r.session_no }}, lượt {{ r.turn }}, {{ "bạn ấy" if r.role == "student" else "mình" }}: {{ r.content }}
{% else %}
Không tìm thấy đoạn nào khớp trong các buổi trước.
{% endfor %}
