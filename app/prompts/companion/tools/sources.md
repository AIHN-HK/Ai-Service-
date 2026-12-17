{#
Kết quả tool self_research_sources.
Biến: sources = [{name, url}]  url rỗng khi nguồn không phải trang web  (knowledge.career_map.sources)
#}
{% for s in sources %}
- {{ s.name }}{{ ": " ~ s.url if s.url else "" }}
{% endfor %}
