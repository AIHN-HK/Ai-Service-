"""ho_so.yaml: the profile form definition is complete and agrees with the schema."""

from typing import get_args

from app.schemas.journey import Resource, SmartGroup, SmartPlan, SmartRow
from app.services.companion import ho_so


def test_step_one_slots_are_well_formed():
    slots = ho_so.slots()
    assert {"so_thich", "kha_nang", "tinh_cach", "han_che", "hoc_tap", "uoc_mo", "holland_phan_hoi"} <= set(slots)
    for d in slots.values():
        assert d.label and d.mo_ta and d.kieu in ("list", "text")
        assert d.toi_thieu >= (1 if d.bat_buoc else 0)
    assert all(ho_so.step_name(n) for n in range(7))


def test_career_form_has_eleven_items_and_chat_items_are_in_it():
    form = ho_so.career_form()
    assert len(form) == 11 and list(form)[-2:] == ["loi_the_voi_toi", "kho_khan_voi_toi"]
    chat = set(ho_so.career_slots())
    assert chat - {"ly_do_chon"} <= set(form)
    c = ho_so.criteria()
    assert set(c["bieu_mau_bat_buoc"]) <= set(form) and c["bieu_mau_toi_thieu"] <= 11


def test_smart_block_matches_schema():
    s = ho_so.smart()
    assert set(s["nhom"]) == set(get_args(SmartGroup)) and set(s["nguon_luc"]) == set(get_args(Resource))
    assert set(s["dau"]) == set(SmartPlan().header())
    assert set(s["cot"]) == {"nhom", "cu_the", "ket_qua", "cach_thuc", "nguon_luc", "thoi_gian"} <= set(SmartRow.model_fields)
    assert set(ho_so.criteria()["ke_hoach_nhom_bat_buoc"]) <= set(s["nhom"])


def test_labels_for_the_page():
    lab = ho_so.labels()
    assert set(lab) == {"buoc", "o", "o_nghe", "bieu_mau_nghe", "quyet_dinh", "smart"}
    assert lab["o"]["so_thich"] == {"label": "Sở thích", "kieu": "list", "toi_thieu": 3, "bat_buoc": True}
