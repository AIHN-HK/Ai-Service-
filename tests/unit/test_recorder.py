"""Recorder: slot filling rules (quotes, duplicates, student edits), appointments, sensitive turns, compression."""

from datetime import timedelta

import pytest

from app.schemas.conversation import StoredMessage
from app.schemas.journey import Appointment, BasketCareer
from app.services.companion.recorder import (Recorder, RecorderResult, SlotsOut, SlotUpdate, TurnRecord, apply_slots,
                                             slots_instructions)
from app.services.companion.session import detect_session
from tests.unit.companion_fakes import FakeRunner, add_slot, at, journey, stores

STUDENT = "Em thích vẽ truyện tranh cả buổi. Em muốn sau này mở studio riêng. Em sẽ hỏi mẹ nhận xét về em."


def rec(text=STUDENT, sensitive=False):
    return TurnRecord(student_key="user-1", session_no=1, turn=2, previous_reply="Bạn thích gì?", student_text=text,
                      reply="Kể thêm nhé.", sensitive=sensitive)


def up(o, text, quote, thao_tac="them", nghe=None, thay_cho=None):
    return SlotUpdate(o=o, thao_tac=thao_tac, text=text, quote=quote, nghe=nghe, thay_cho=thay_cho)


def out(*updates, moi=(), xong=(), tom_tat="Nói về vẽ."):
    return SlotsOut(cap_nhat=list(updates), viec_hen_moi=list(moi), viec_hen_xong=list(xong), tom_tat_cuon=tom_tat)


def started():
    j = journey()
    detect_session(j, 1, at(), timedelta(hours=3))
    return j


def test_list_slot_needs_a_real_quote_and_no_duplicate():
    j, res = started(), RecorderResult()
    apply_slots(j, out(up("so_thich", "Vẽ truyện tranh cả buổi", "thích vẽ truyện tranh cả buổi"),
                       up("so_thich", "Đá bóng", "em thích đá bóng"),
                       up("so_thich", "vẽ truyện tranh cả buổi", "Em thích vẽ"),
                       up("khong_co", "x", "Em thích vẽ")), rec(), res)
    (item,) = j.slot("so_thich")
    assert item.text == "Vẽ truyện tranh cả buổi" and item.source == "chat" and (item.session_no, item.turn) == (1, 2)
    assert [why for _, why in res.dropped] == ["quote not in the student's message", "duplicate", "unknown slot"]
    assert j.current_session.rolling_summary == "Nói về vẽ."


def test_text_slot_is_replaced_unless_the_student_edited_it():
    j, res = started(), RecorderResult()
    add_slot(j, "uoc_mo", "làm họa sĩ")
    apply_slots(j, out(up("uoc_mo", "Mở studio riêng", "muốn sau này mở studio riêng", "thay")), rec(), res)
    assert [i.text for i in j.slot("uoc_mo")] == ["Mở studio riêng"]
    j.slot("uoc_mo")[0].edited = True
    res = RecorderResult()
    apply_slots(j, out(up("uoc_mo", "Có studio", "mở studio riêng", "thay")), rec(), res)
    assert [i.text for i in j.slot("uoc_mo")] == ["Mở studio riêng"] and res.dropped[0][1] == "edited by the student"


def test_career_slots_fill_reason_and_append_without_touching_student_items():
    j, res = started(), RecorderResult()
    j.basket = [BasketCareer(name="Họa sĩ", bieu_mau={"loi_the_voi_toi": "Vẽ nhanh"}, student_keys=["kho_khan_voi_toi"])]
    apply_slots(j, out(up("ly_do_chon", "Thích vẽ truyện tranh", "thích vẽ truyện tranh", nghe="họa sĩ"),
                       up("loi_the_voi_toi", "Vẽ được cả buổi", "vẽ truyện tranh cả buổi", nghe="Họa sĩ"),
                       up("kho_khan_voi_toi", "Ngại", "Em thích vẽ", nghe="Họa sĩ"),
                       up("ly_do_chon", "x", "Em thích vẽ", nghe="Kế toán")), rec(), res)
    c = j.basket[0]
    assert c.ly_do_chon == "Thích vẽ truyện tranh" and c.bieu_mau["loi_the_voi_toi"] == "Vẽ nhanh. Vẽ được cả buổi"
    assert "kho_khan_voi_toi" not in c.bieu_mau
    assert [why for _, why in res.dropped] == ["edited by the student", "career not in the basket"]
    assert res.written == ["[họa sĩ] ly_do_chon: Thích vẽ truyện tranh", "[Họa sĩ] loi_the_voi_toi: Vẽ được cả buổi"]


def test_appointments_are_caught_once_and_closed():
    j, res = started(), RecorderResult()
    j.appointments = [Appointment(id=1, text="hỏi mẹ nhận xét về mình", session_no=1, turn=2),
                      Appointment(id=2, text="đọc về nghề họa sĩ", session_no=1)]
    apply_slots(j, out(moi=["Hỏi mẹ nhận xét về em", "Điền biểu mẫu nghề Họa sĩ", " "], xong=[2, 9]), rec(), res)
    assert [a.text for a in j.appointments] == ["hỏi mẹ nhận xét về mình", "đọc về nghề họa sĩ",
                                                "Điền biểu mẫu nghề Họa sĩ"]
    assert j.appointments[2].by == "recorder" and res.new_appointments == [3] and res.done_appointments == [2]
    assert j.appointments[1].done and j.appointments[1].done_by == "chat"


def test_sensitive_turn_only_updates_the_summary():
    j, res = started(), RecorderResult()
    apply_slots(j, out(up("lo_lang", "Sợ thi trượt", "Em thích vẽ"), moi=["hỏi mẹ"], xong=[1],
                       tom_tat="Bạn ấy chia sẻ chuyện buồn."), rec(sensitive=True), res)
    assert j.slots == {} and j.appointments == [] and not res.written
    assert j.current_session.rolling_summary == "Bạn ấy chia sẻ chuyện buồn."


def test_instructions_list_the_slots_from_ho_so():
    text = slots_instructions()
    assert "- so_thich: Sở thích." in text and "- holland_phan_hoi:" in text and "(một mục; ghi mới thì thay)" in text
    assert "- loi_the_voi_toi: Lợi thế và ý nghĩa với tôi." in text and "LƯỢT NHẠY CẢM" in text


@pytest.mark.asyncio
async def test_after_turn_writes_under_lock_and_compresses_long_sessions(monkeypatch):
    journeys, messages, lock = stores()
    j = started()
    add_slot(j, "so_thich", "đọc truyện")
    j.current_session.turns = 5
    await journeys.save(j)
    await messages.add([StoredMessage(student_key="user-1", chat_session_id=1, session_no=1, turn=t, role="student",
                                      content=f"tin {t}", created_at=at()) for t in range(1, 6)])
    monkeypatch.setattr("app.services.companion.recorder.settings.COMPANION_COMPRESS_AFTER_TURNS", 3)
    monkeypatch.setattr("app.services.companion.recorder.settings.COMPANION_KEEP_LAST_TURNS", 2)
    runner = FakeRunner({"recorder_slots": [out(up("so_thich", "Vẽ truyện tranh", "vẽ truyện tranh"))],
                         "recorder_summary": ["Đầu buổi: nói về sở thích."]})
    res = await Recorder(journeys, messages, lock, runner=runner).after_turn(rec())
    assert res.written == ["so_thich: Vẽ truyện tranh"] and res.compressed
    assert "so_thich (Sở thích): đọc truyện" in runner.prompts["recorder_slots"][0]
    assert "tin 1" in runner.prompts["recorder_summary"][0] and "tin 4" not in runner.prompts["recorder_summary"][0]
    saved = await journeys.get("user-1")
    assert [i.text for i in saved.slot("so_thich")] == ["đọc truyện", "Vẽ truyện tranh"]
    assert saved.current_session.compressed_turns == 3 and saved.current_session.head_summary
