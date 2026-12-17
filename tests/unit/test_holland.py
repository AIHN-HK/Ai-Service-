"""Holland: Backend's test_json shape, 0-6 scale, special cases scaled, legacy 0-18 scale."""

from app.services.knowledge import holland
from tests.unit.companion_fakes import TEST_JSON


def test_reads_backend_shape():
    assert holland.scores_of(TEST_JSON)["S"] == 5
    assert holland.ranked(TEST_JSON) == ["S", "A", "E", "I", "C", "R"]
    assert holland.top3(TEST_JSON) == ["S", "A", "E"]
    # ranked as objects only, without scores / top3
    only_ranked = {"ranked": TEST_JSON["ranked"]}
    assert holland.scores_of(only_ranked)["R"] == 1
    assert holland.top3(only_ranked) == ["S", "A", "E"]


def test_backend_order_wins_on_ties():
    tie = {"ranked": [{"type": "E", "score": 4}, {"type": "A", "score": 4}, {"type": "S", "score": 3},
                      {"type": "I", "score": 2}, {"type": "C", "score": 1}, {"type": "R", "score": 0}]}
    assert holland.ranked(tie)[:2] == ["E", "A"]


def test_special_cases_on_six_point_scale():
    assert holland.special_case({g: 4 for g in "RIASEC"}, 6) == "all_high"
    assert holland.special_case({g: 2 for g in "RIASEC"}, 6) == "all_low"
    assert holland.special_case({"R": 5, "S": 5, "I": 1, "A": 1, "E": 1, "C": 3}, 6) == "opposite"
    assert holland.special_case(holland.scores_of(TEST_JSON), 6) is None


def test_special_cases_on_legacy_scale():
    assert holland.special_case({g: 12 for g in "RIASEC"}, 18) == "all_high"
    assert holland.special_case({g: 6 for g in "RIASEC"}, 18) == "all_low"
    assert holland.special_case({g: 7 for g in "RIASEC"}, 18) is None


def test_scale_detection():
    assert holland.max_score(TEST_JSON) == 6
    assert holland.max_score({"scores": {"R": 15, "I": 3}}) == 18
    assert holland.max_score({"scores": {"R": 1}, "max_score": 10}) == 10


def test_result_data_and_group_names():
    data = holland.result_data(TEST_JSON)
    assert data["max_score"] == 6
    assert data["scores"][0] == {"group": "S", "name": "Xã hội", "score": "5"}
    assert [t["group"] for t in data["top3"]] == ["S", "A", "E"]
    assert holland.normalize_group("nhóm Nghiệp vụ") == "C"
    assert holland.normalize_group("xa hoi") == "S"
    assert holland.normalize_group("???") is None
    assert not holland.has_result({}) and holland.has_result(TEST_JSON)
