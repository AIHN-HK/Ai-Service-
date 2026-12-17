"""Journey REST API over in-memory storage."""

import pytest
from fastapi.testclient import TestClient

from app.api import deps
from app.schemas.journey import BasketCareer, Journey, SessionMeta
from app.services.journey_service import JourneyService
from tests.unit.companion_fakes import at, stores

BASE = "/api/v1/journey/user-1"


@pytest.fixture
def api():
    journeys, messages, lock = stores()
    deps.override(journey_service=JourneyService(journeys, messages, lock))
    from app.main import app
    yield TestClient(app), journeys
    deps.reset()


def test_get_empty_journey(api):
    client, _ = api
    data = client.get(BASE).json()
    assert data["revision"] == 0 and data["current_step"] == 0 and data["welcome"].startswith("Chào bạn")
    assert [s["step"] for s in data["steps"]] == [1, 2, 3, 4, 5] and data["steps"][2]["label"] == "Hiểu trường đào tạo"
    assert len(data["ho_so_labels"]["bieu_mau_nghe"]) == 11 and data["ho_so_labels"]["o"]["uoc_mo"]["kieu"] == "text"
    assert "log" not in data and "safety_events" not in data


@pytest.mark.asyncio
async def test_welcome_only_before_the_first_session(api):
    client, journeys = api
    await journeys.save(Journey(student_key="user-1", sessions=[SessionMeta(no=1, chat_session_id=1, started_at=at(),
                                                                            last_at=at())]))
    assert client.get(BASE).json()["welcome"] is None


def test_slots_add_edit_delete_with_revisions(api):
    client, _ = api
    r = client.post(f"{BASE}/slots/so_thich", json={"revision": 0, "text": "thích vẽ"})
    item = r.json()["slots"]["so_thich"][0]
    assert r.status_code == 200 and item["source"] == "student" and item["edited"]
    assert r.json()["cap_nhat_web"][0]["form"] == "ho_so" and r.json()["cap_nhat_web"][0]["detail"] == "Sở thích"
    r = client.patch(f"{BASE}/slots/so_thich/1", json={"revision": 1, "text": "vẽ truyện tranh"})
    assert r.json()["slots"]["so_thich"][0]["text"] == "vẽ truyện tranh" and r.json()["revision"] == 2
    assert client.patch(f"{BASE}/slots/so_thich/1", json={"revision": 1, "text": "cũ"}).status_code == 409
    assert client.patch(f"{BASE}/slots/so_thich/9", json={"revision": 2, "text": "x"}).status_code == 404
    assert client.post(f"{BASE}/slots/khong_co", json={"revision": 2, "text": "x"}).status_code == 422
    assert client.delete(f"{BASE}/slots/so_thich/1", params={"revision": 2}).json()["slots"]["so_thich"] == []


def test_text_slot_keeps_one_item(api):
    client, _ = api
    client.post(f"{BASE}/slots/uoc_mo", json={"revision": 0, "text": "làm họa sĩ"})
    data = client.post(f"{BASE}/slots/uoc_mo", json={"revision": 1, "text": "mở studio"}).json()
    assert [i["text"] for i in data["slots"]["uoc_mo"]] == ["mở studio"]


@pytest.mark.asyncio
async def test_basket_rules_career_form_and_reason(api):
    client, journeys = api
    await journeys.save(Journey(student_key="user-1", basket=[BasketCareer(name=f"N{i}") for i in range(5)]))
    assert client.post(f"{BASE}/basket", json={"revision": 1, "name": "N6"}).status_code == 422
    assert client.post(f"{BASE}/basket", json={"revision": 1, "name": "n1"}).status_code == 422
    bad = client.put(f"{BASE}/basket/N1/form", json={"revision": 1, "bieu_mau": {"salary": "10"}})
    assert bad.status_code == 422
    r = client.put(f"{BASE}/basket/n1/form", json={"revision": 1, "bieu_mau": {"muc_luong": "10 triệu", "dinh_nghia": " "}})
    c = r.json()["basket"][1]
    assert c["bieu_mau"] == {"muc_luong": "10 triệu"} and c["student_keys"] == ["muc_luong"]
    assert r.json()["cap_nhat_web"][-1] == {**r.json()["cap_nhat_web"][-1], "form": "bieu_mau_nghe", "detail": "N1"}
    r = client.put(f"{BASE}/basket/N1/reason", json={"revision": 2, "ly_do_chon": "thích tính toán"})
    assert r.json()["basket"][1]["ly_do_chon"] == "thích tính toán" and "ly_do_chon" in r.json()["basket"][1]["student_keys"]
    assert client.delete(f"{BASE}/basket/N9", params={"revision": 3}).status_code == 404
    assert len(client.delete(f"{BASE}/basket/n0", params={"revision": 3}).json()["basket"]) == 4


def test_career_name_with_a_slash_can_be_edited_and_removed(api):
    client = api[0]
    name = "Ti%E1%BA%BFp%20t%C3%A2n%2F%20Nh%C3%A2n%20vi%C3%AAn%20qu%E1%BA%A7y%20th%C3%B4ng%20tin"
    client.post(f"{BASE}/basket", json={"revision": 0, "name": "Tiếp tân/ Nhân viên quầy thông tin"})
    r = client.put(f"{BASE}/basket/{name}/form", json={"revision": 1, "bieu_mau": {"muc_luong": "8 triệu"}})
    assert r.json()["basket"][0]["bieu_mau"] == {"muc_luong": "8 triệu"}
    r = client.put(f"{BASE}/basket/{name}/reason", json={"revision": 2, "ly_do_chon": "thích giao tiếp"})
    assert r.json()["basket"][0]["ly_do_chon"] == "thích giao tiếp"
    assert client.delete(f"{BASE}/basket/{name}", params={"revision": 3}).json()["basket"] == []


def test_schools_form_makes_step_three_solid(api):
    client, _ = api
    client.post(f"{BASE}/basket", json={"revision": 0, "name": "Giáo viên"})
    form = {"entries": [{"career": "Giáo viên", "school_name": "ĐHSP", "cutoff_scores": "27"}]}
    data = client.put(f"{BASE}/forms/schools", json={"revision": 1, "form": form}).json()
    assert data["steps"][2]["status"] == "solid" and data["cap_nhat_web"][-1]["form"] == "schools"
    bad = {"entries": [{"career": "Giáo viên", "school_name": f"T{i}"} for i in range(6)]}
    assert client.put(f"{BASE}/forms/schools", json={"revision": 2, "form": bad}).status_code == 422


def test_decision_and_experience(api):
    client, _ = api
    exp = {"entries": [{"career": "Giáo viên", "tasks_done": "trợ giảng", "fit_score": 8}]}
    client.put(f"{BASE}/forms/experience", json={"revision": 0, "form": exp})
    data = client.put(f"{BASE}/decision", json={"revision": 1, "nghe": "Giáo viên", "truong": "ĐHSP"}).json()
    assert data["quyet_dinh"]["source"] == "student" and data["steps"][3]["status"] == "solid"
    assert client.put(f"{BASE}/decision", json={"revision": 2, "nghe": ""}).json()["quyet_dinh"] is None
    bad = {"entries": [{"career": "Giáo viên", "tasks_done": "trợ giảng", "fit_score": 11}]}
    assert client.put(f"{BASE}/forms/experience", json={"revision": 3, "form": bad}).status_code == 422


def test_smart_plan(api):
    client, _ = api
    row = {"cu_the": "Ôn Toán", "ket_qua": "8.5", "cach_thuc": "mỗi tối", "nguon_luc": ["ca_nhan"], "thoi_gian": "T5"}
    plan = {"uoc_mo": "ổn định", "muc_tieu_ngan_han": "đỗ ĐHSP", "muc_tieu_dai_han": "giáo viên giỏi",
            "cam_ket": "Sư phạm Toán", "rows": [{"nhom": g, **row} for g in ("hoc_tap", "ky_nang_mem", "khac",
                                                                              "khac", "khac")]}
    data = client.put(f"{BASE}/forms/plan", json={"revision": 0, "form": plan}).json()
    assert data["steps"][4]["status"] == "solid" and data["plan"]["rows"][1]["nhom"] == "ky_nang_mem"
    plan["rows"][0]["nhom"] = "study"
    assert client.put(f"{BASE}/forms/plan", json={"revision": 1, "form": plan}).status_code == 422


def test_internal_key_required_when_configured(api, monkeypatch):
    client, _ = api
    monkeypatch.setattr(deps.settings, "INTERNAL_API_KEY", "secret")
    assert client.get(BASE).status_code == 401
    assert client.get(BASE, headers={"X-Internal-Key": "wrong"}).status_code == 401
    assert client.get(BASE, headers={"X-Internal-Key": "secret"}).status_code == 200
