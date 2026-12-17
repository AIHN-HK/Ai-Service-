"""Journey schema: defaults, validation, helpers."""

import pytest
from pydantic import ValidationError

from app.schemas.journey import BasketCareer, Journey, SchoolEntry, SchoolsForm, SmartRow
from tests.unit.companion_fakes import add_slot, at, journey


def test_empty_journey_defaults_and_json_roundtrip():
    j = journey()
    assert j.current_step == 0 and j.slots == {} and j.basket == [] and j.quyet_dinh is None
    assert j.plan.is_empty() and j.cap_nhat_web == [] and j.safety_events == [] and j.current_session is None
    add_slot(j, "so_thich", "vẽ")
    again = Journey.model_validate_json(j.model_dump_json())
    assert again.slot("so_thich")[0].text == "vẽ" and again.slot("kha_nang") == []


def test_current_step_is_bounded():
    with pytest.raises(ValidationError):
        Journey(student_key="u", current_step=7)
    with pytest.raises(ValidationError):
        Journey(student_key="u", current_step=-1)


def test_at_most_five_schools_per_career():
    ok = [SchoolEntry(career="Giáo viên", school_name=f"T{i}") for i in range(5)]
    SchoolsForm(entries=ok + [SchoolEntry(career="Kế toán", school_name="T")])
    with pytest.raises(ValidationError):
        SchoolsForm(entries=ok + [SchoolEntry(career="giáo  viên", school_name="T6")])


def test_smart_row_columns():
    row = SmartRow(nhom="hoc_tap", cu_the="Ôn Toán", ket_qua="8.5", cach_thuc="mỗi tối", thoi_gian="tháng 5")
    assert row.missing_columns() == ["nguon_luc"] and not row.is_smart()
    assert SmartRow(**{**row.model_dump(), "nguon_luc_ghi_chu": "cô chủ nhiệm"}).is_smart()
    assert SmartRow(**{**row.model_dump(), "nguon_luc": ["gia_dinh"]}).is_smart()
    with pytest.raises(ValidationError):
        SmartRow(nhom="khong_co")


def test_web_updates_are_deduplicated_while_unseen():
    j = journey()
    j.note_web_update("schools", at=at())
    j.note_web_update("schools", at=at(minutes=5))
    assert len(j.unseen_web_updates()) == 1 and j.cap_nhat_web[0].at == at(minutes=5)
    j.cap_nhat_web[0].seen = True
    j.note_web_update("schools")
    j.note_web_update("bieu_mau_nghe", "Giáo viên")
    assert len(j.cap_nhat_web) == 3 and len(j.unseen_web_updates()) == 2
    for i in range(60):
        j.note_web_update("ho_so", str(i))
    assert len(j.cap_nhat_web) == 50


def test_lookup_helpers():
    j = journey(basket=[BasketCareer(name="Giáo  viên Tiểu học")])
    assert j.find_basket("giáo viên tiểu HỌC").name == "Giáo  viên Tiểu học" and j.find_basket(None) is None
    add_slot(j, "so_thich", "vẽ", "đọc")
    add_slot(j, "uoc_mo", "mở lớp vẽ")
    assert j.next_slot_id() == 4 and j.find_slot_item(3)[0] == "uoc_mo" and j.find_slot_item(9) is None
