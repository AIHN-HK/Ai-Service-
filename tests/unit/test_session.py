"""Session boundaries: new day (Vietnam time), gap, new chat; closing; compression helpers."""

from datetime import datetime, timedelta, timezone

from app.services.companion import session as S
from tests.unit.companion_fakes import at, journey

GAP = timedelta(hours=3)  # T0 = 08:00 UTC = 15:00 in Vietnam


def test_first_message_opens_session_one():
    j = journey()
    t = S.detect_session(j, 7, at(), GAP)
    assert t.is_new and t.reason == "first" and j.current_session.no == 1 and j.current_session.chat_session_id == 7


def test_same_day_short_gap_continues():
    j = journey()
    S.detect_session(j, 1, at(), GAP)
    t = S.detect_session(j, 1, at(hours=2, minutes=59), GAP)
    assert not t.is_new and t.reason == "continue" and len(j.sessions) == 1


def test_same_day_after_gap_is_returned_and_closes_old_session():
    j = journey()
    S.detect_session(j, 1, at(), GAP)
    j.current_session.rolling_summary = "Nói về vẽ."
    t = S.detect_session(j, 1, at(hours=3), GAP)  # 18:00 in Vietnam, same day
    assert t.is_new and t.reason == "returned" and t.previous.no == 1 and j.current_session.no == 2
    assert j.sessions[0].ended_at == at() and j.sessions[0].summary == "Nói về vẽ."


def test_new_day_in_vietnam_time_even_after_a_short_gap():
    j = journey()
    late = datetime(2026, 12, 1, 16, 30, tzinfo=timezone.utc)  # 23:30 in Vietnam
    S.detect_session(j, 1, late, GAP)
    t = S.detect_session(j, 1, late + timedelta(hours=1), GAP)  # 00:30 the next day in Vietnam
    assert t.is_new and t.reason == "new_day" and t.gap == timedelta(hours=1)
    t = S.detect_session(j, 2, late + timedelta(days=3), GAP)  # new day wins over new chat
    assert t.reason == "new_day" and len(j.sessions) == 3
    assert S.vn_date(datetime(2026, 12, 1, 17, 0)) == datetime(2026, 12, 2).date()  # naive = UTC


def test_another_chat_the_same_day_opens_a_session():
    j = journey()
    S.detect_session(j, 1, at(), GAP)
    t = S.detect_session(j, 2, at(minutes=10), GAP)
    assert t.is_new and t.reason == "new_chat" and j.current_session.chat_session_id == 2
    assert j.sessions[0].summary is None
    S.close_session(j.sessions[1], "(trống)")
    assert j.sessions[1].summary == "(trống)"


def test_gap_text_and_compression_helpers():
    assert [S.describe_gap(timedelta(minutes=m)) for m in (20, 180, 60 * 50, 60 * 24 * 21)] == \
        ["20 phút", "3 giờ", "2 ngày", "3 tuần"]
    j = journey()
    S.detect_session(j, 1, at(), GAP)
    s = j.current_session
    s.turns = 41
    assert S.needs_compression(s, 30) and S.compression_range(s, 10) == (0, 31)
    S.apply_compression(s, "đầu buổi", 31)
    assert not S.needs_compression(s, 30) and s.head_summary == "đầu buổi"
    s.rolling_summary = "cuối buổi"
    S.close_session(s)
    assert s.summary == "đầu buổi cuối buổi"
