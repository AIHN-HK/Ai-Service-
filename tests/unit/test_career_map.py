"""Career map (ACT) lookups from data/knowledge/act_map.json."""

from app.services.knowledge import career_map


def test_area_and_cluster():
    a = career_map.area("S")
    assert a and a["nhom"]
    letter = a["nhom"][0]["chu"]
    found = career_map.cluster(letter)
    assert found and found[1]["chu"] == letter
    assert career_map.area("X") is None


def test_search_and_find():
    name = career_map.all_career_names()[0]
    assert career_map.find_career(name.upper()) == name
    hits = career_map.search_careers(name)
    assert hits and hits[0]["name"] == name and {"code", "letter", "cluster", "area"} <= set(hits[0])
    assert career_map.find_career("nghề không tồn tại xyz") is None


def test_sources_by_topic():
    assert "Tuyensinh247" in career_map.sources("điểm chuẩn trường sư phạm")[0]["name"]
    assert "O*NET" in career_map.sources("nghề giáo viên")[0]["name"]


def test_similar_careers_when_the_name_is_not_on_the_map():
    # "mầm non" is "mẫu giáo" on the (translated) map; "tiểu học" teachers are not on it at all
    assert career_map.search_careers("Giáo viên mầm non") == []
    assert career_map.similar_careers("Giáo viên mầm non")[0]["name"].startswith("Giáo viên mẫu giáo")
    near = [x["name"] for x in career_map.similar_careers("giáo viên tiểu học")]
    assert near and all(n.startswith("Giáo viên") for n in near)  # word pairs, not lone syllables like "viên"
    assert career_map.similar_careers("xyz abc") == []


def test_career_search_not_found_tells_the_agent_to_stop_searching():
    from app.services.companion.tools import _lookup_career_map
    out = _lookup_career_map(None, career_name="Giáo viên tiểu học")
    assert "Giáo viên mẫu giáo" in out and "Đừng tra tiếp" in out and "ngoài bản đồ" in out
