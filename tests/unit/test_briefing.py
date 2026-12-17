"""Instructions = system + current step card + briefing (no LLM)."""

from datetime import timedelta

from app.schemas.journey import Appointment, BasketCareer
from app.services.companion.briefing import SYSTEM, WELCOME, build_briefing, build_instructions, step_card
from app.services.companion.session import detect_session
from tests.unit.companion_fakes import TEST_JSON, add_slot, at, fill_step, journey

GAP = timedelta(hours=3)


def started(**kw):
    j = journey(test_json=TEST_JSON, **kw)
    t = detect_session(j, 1, at(), GAP)
    return j, t


def test_instructions_are_system_then_current_step_card_then_briefing():
    j, t = started(current_step=1)
    text = build_instructions(j, t)
    assert text.startswith(SYSTEM)
    assert text.index("THẺ BƯỚC: 1. HIỂU BẢN THÂN") < text.index("BẢN TIN (buổi 1)")
    assert "THẺ BƯỚC: 2" not in text
    j.current_step = 3
    assert "THẺ BƯỚC: 3. HIỂU TRƯỜNG" in build_instructions(j)


def test_step_cards_for_intro_and_done():
    assert "sẵn sàng" in step_card(0) and "chuyen_buoc" in step_card(0)
    assert "ĐÃ XONG HÀNH TRÌNH" in step_card(6)
    assert "còn câu hỏi nào" in WELCOME or "câu hỏi nào" in WELCOME


def test_greeting_by_session_reason():
    j, t = started()
    assert "lượt đầu tiên" in build_briefing(j, t)
    t = detect_session(j, 1, at(hours=4), GAP)
    text = build_briefing(j, t)
    assert "quay lại sau 4 giờ, trong cùng ngày" in text and "BUỔI MỚI" in text
    t = detect_session(j, 1, at(days=2), GAP)
    text = build_briefing(j, t)
    assert "sang ngày mới" in text and "nhắc ngắn tiến độ" in text and "buổi 3" in text
    assert "BUỔI MỚI" not in build_briefing(j, None)


def test_ready_step_invites_next_step_otherwise_lists_missing():
    j, _ = started(current_step=1)
    text = build_briefing(j)
    assert "Còn thiếu: Sở thích (cần 3, đang có 0)" in text and "ĐÃ ĐỦ" not in text
    fill_step(j, 1)
    text = build_briefing(j)
    assert "Bước này ĐÃ ĐỦ" in text and "sang bước 2 (Hiểu ngành nghề)" in text
    j.current_step = 0
    assert "Còn thiếu" not in build_briefing(j) and "ĐÃ ĐỦ" not in build_briefing(j)


def test_profile_holland_and_basket():
    j, _ = started(current_step=2)
    add_slot(j, "so_thich", "vẽ truyện tranh")
    add_slot(j, "uoc_mo", "mở studio", edited=True)
    j.basket = [BasketCareer(name="Họa sĩ", on_map=True, ly_do_chon="thích vẽ",
                             bieu_mau={"loi_the_voi_toi": "vẽ nhanh", "dinh_nghia": "x"})]
    text = build_briefing(j)
    assert "- Sở thích: vẽ truyện tranh" in text and "- Ước mơ: mở studio*" in text
    assert "Xã hội (S): 5/6" in text and "Top 3: Xã hội (S), Nghệ thuật (A), Quản lý (E)" in text
    assert "không nói chữ cái" in text
    assert "Họa sĩ: biểu mẫu 2/11; lý do chọn: thích vẽ; lợi thế: vẽ nhanh" in text


def test_web_updates_and_sensitive_turn():
    j, _ = started(current_step=3)
    j.note_web_update("schools")
    j.note_web_update("bieu_mau_nghe", "Giáo viên")
    text = build_briefing(j)
    assert "MỚI TRÊN WEB" in text and "- Biểu mẫu trường" in text and "- Biểu mẫu nghề: Giáo viên" in text
    for u in j.cap_nhat_web:
        u.seen = True
    assert "MỚI TRÊN WEB" not in build_briefing(j)
    assert "LƯỢT NÀY NHẠY CẢM" in build_briefing(j, sensitive=True)
    assert "LƯỢT NÀY NHẠY CẢM" not in build_briefing(j)


def test_appointments_previous_summary_and_forms():
    j, _ = started(current_step=5)
    j.current_session.rolling_summary = "Bàn về nghề giáo."
    detect_session(j, 1, at(days=1), GAP)
    j.appointments = [Appointment(id=1, text="hỏi mẹ", session_no=1), Appointment(id=2, text="xong", session_no=1,
                                                                                 done=True)]
    fill_step(j, 2)
    fill_step(j, 4)
    fill_step(j, 5)
    text = build_briefing(j)
    assert "[1] hỏi mẹ (buổi 1)" in text and "[2]" not in text
    assert "Tóm tắt buổi trước (buổi 1): Bàn về nghề giáo." in text
    assert "Quyết định: Giáo viên, trường ĐHSP" in text and "Kế hoạch SMART: 5 hoạt động, 5 đủ 5 cột" in text
    assert "Biểu mẫu trải nghiệm: Giáo viên (tự chấm 8/10)" in text
