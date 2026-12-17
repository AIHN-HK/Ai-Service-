{#
Kết quả tool read_student_forms.
Biến: show = {careers, schools, experience, plan} (bool, phần nào được yêu cầu)
      careers = [{name, ly_do_chon, form: {<mục>: str}}]  form chỉ gồm mục đã điền
      form_labels = {<mục>: nhãn}  (ho_so.yaml > bieu_mau_nghe)
      schools = [SchoolEntry dict], experience = [ExperienceEntry dict]
      plan = None | SmartPlan dict; smart = ho_so.yaml > smart (nhãn phần đầu, nhóm, nguồn lực)
#}
{% if show.careers %}
## Biểu mẫu nghề (bước 2)
{% for c in careers %}
{{ c.name }}{{ " (lý do chọn: " ~ c.ly_do_chon ~ ")" if c.ly_do_chon else "" }}:
{% for k, v in c.form.items() %}
- {{ form_labels[k] }}: {{ v }}
{% else %}
- (chưa điền mục nào)
{% endfor %}
{% else %}
(rổ nghề trống)
{% endfor %}
{% endif %}
{% if show.schools %}
## Biểu mẫu trường (bước 3)
{% for s in schools %}
- {{ s.school_name }} (nghề {{ s.career }}): tổ hợp/điều kiện: {{ s.admission_combination or "-" }}; điểm chuẩn: {{ s.cutoff_scores or "-" }}; chỉ tiêu: {{ s.quota or "-" }}; phương thức: {{ s.admission_method or "-" }}; môi trường: {{ s.environment or "-" }}; địa điểm: {{ s.location or "-" }}; ký túc xá: {{ s.dormitory or "-" }}; học phí: {{ s.tuition or "-" }}; kết nối việc làm: {{ s.job_network or "-" }}
{% else %}
(chưa điền)
{% endfor %}
{% endif %}
{% if show.experience %}
## Biểu mẫu trải nghiệm nghề (bước 4)
{% for e in experience %}
- {{ e.career }}: việc đã làm: {{ e.tasks_done or "-" }}; thích: {{ e.liked or "-" }}; không thích: {{ e.disliked or "-" }}; nghề đòi hỏi: {{ e.required_qualities or "-" }}; tự chấm phù hợp: {{ (e.fit_score ~ "/10") if e.fit_score else "chưa chấm" }}
{% else %}
(chưa điền)
{% endfor %}
{% endif %}
{% if show.plan %}
## Kế hoạch SMART (bước 5)
{% if plan %}
{% for k, label in smart.dau.items() %}
{{ label }}: {{ plan[k] or "(chưa ghi)" }}
{% endfor %}
{% for r in plan.rows %}
- [{{ smart.nhom[r.nhom] }}] {{ r.cu_the or "(chưa ghi hoạt động)" }}; kết quả đo được: {{ r.ket_qua or "-" }}; cách thức: {{ r.cach_thuc or "-" }}; nguồn lực: {% for x in r.nguon_luc %}{{ smart.nguon_luc[x] }}{{ ", " if not loop.last else "" }}{% else %}-{% endfor %}{{ " (" ~ r.nguon_luc_ghi_chu ~ ")" if r.nguon_luc_ghi_chu else "" }}; thời gian: {{ r.thoi_gian or "-" }}
{% else %}
(chưa có hoạt động nào)
{% endfor %}
{% else %}
(chưa điền)
{% endif %}
{% endif %}
