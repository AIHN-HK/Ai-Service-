{#
Đầu vào của thư ký cho một lượt vừa xong.
Biến: profile, basket (xem shared/profile_compact.md), appointments [{id, text}] chưa xong, rolling_summary,
      session_no, turn, sensitive (bool), previous_reply ("" nếu mở đầu), student_text, reply.
#}
HỒ SƠ HIỆN CÓ:
{% include "companion/shared/profile_compact.md" %}

VIỆC ĐÃ HẸN CHƯA XONG:
{% for a in appointments %}
- [{{ a.id }}] {{ a.text }}
{% else %}
(không có)
{% endfor %}

TÓM TẮT BUỔI NÀY ĐẾN TRƯỚC LƯỢT NÀY:
{{ rolling_summary or "(chưa có)" }}

LƯỢT VỪA XONG (buổi {{ session_no }}, lượt {{ turn }}){{ " - LƯỢT NHẠY CẢM" if sensitive else "" }}:
Người đồng hành (trước đó): {{ previous_reply or "(mở đầu)" }}
HỌC SINH: {{ student_text }}
Người đồng hành (trả lời): {{ reply }}
