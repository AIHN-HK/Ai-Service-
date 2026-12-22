"""Prompts: every template parses, static prompts have no variables, phrases render, tool descriptions match."""

from jinja2 import meta

from app.services.companion.tools import TOOLS
from app.utils.prompt_loader import environment, load_yaml, render, render_phrase, template_names

STATIC = ["companion/agent/system.md", "companion/agent/welcome.md", "companion/recorder/summary.md",
          "companion/guard/classify.md", "companion/guard/crisis_reply.md"] + \
         [f"companion/agent/steps/{n}.md" for n in ("0_gioi_thieu", "1_hieu_ban_than", "2_hieu_nghe", "3_hieu_truong",
                                                    "4_trai_nghiem", "5_ke_hoach", "done")]


def test_all_templates_parse():
    env = environment()
    names = [n for n in template_names("companion/") if n.endswith(".md")]
    assert len(names) >= 26
    for n in names:
        env.parse(env.loader.get_source(env, n)[0])


def test_static_prompts_have_no_variables():
    env = environment()
    for n in STATIC:
        assert meta.find_undeclared_variables(env.parse(env.loader.get_source(env, n)[0])) == set(), n
        assert render(n)


def test_step_replies_render():
    path = "companion/tools/replies.yaml"
    assert render_phrase(path, "step.skip", current=2) == \
        "Đi từng bước một: từ bước 2 chỉ sang được bước 3 (hoặc quay lại bước trước)."
    assert "a; b" in render_phrase(path, "step.moved_early", n=2, label="X", current=1, missing=["a", "b"])
    assert "chưa có trong rổ" not in render_phrase(path, "decision.recorded", nghe="a", truong="", in_basket=True)
    one = render_phrase(path, "basket.added", name="a", basket=["a"], on_map=False, min=2)
    assert "không có trên bản đồ" in one and "1/2" in one and "trang Hành trình" not in one
    two = render_phrase(path, "basket.added", name="b", basket=["a", "b"], on_map=True, min=2)
    assert "trang Hành trình" in two and "chọn thêm" not in two


def test_missing_phrases_render():
    path = "companion/shared/labels.yaml"
    assert render_phrase(path, "thieu.o", label="Sở thích", need=3, have=1) == "Sở thích (cần 3, đang có 1)"
    assert render_phrase(path, "thieu.o", label="Ước mơ", need=1, have=0) == "Ước mơ"


def test_tool_descriptions_come_from_yaml():
    spec = load_yaml("companion/tools/descriptions.yaml")
    assert {t.name for t in TOOLS} == set(spec)
    assert {"chuyen_buoc", "record_decision"} <= set(spec)
    assert not {"view_holland_result", "record_holland_hypothesis"} & set(spec)
    for t in TOOLS:
        assert t.description == spec[t.name]["description"].strip()
        for p, schema in t.params_json_schema.get("properties", {}).items():
            assert schema["description"] == spec[t.name]["params"][p].strip()


def test_system_prompt_keeps_the_agreed_rules():
    text = render("companion/agent/system.md")
    for must in ("chuyen_buoc", "câu nối nhẹ về hành trình", "NGOẠI LỆ", "111", "115", "MỚI TRÊN WEB",
                 "# Tra cứu thông tin", "search_knowledge", "search_web", "KHÔNG tra khi"):
        assert must in text, must
