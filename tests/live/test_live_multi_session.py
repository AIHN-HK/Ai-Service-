"""Live: two sessions. Back two days later: new day, the agent greets, recaps and asks about the appointment."""

import asyncio
from datetime import timedelta

from app.schemas.journey import Journey

from ._common import T0, TEST_JSON, build, chat, live, show_profile


@live
def test_second_session_remembers_the_first():
    async def main():
        svc, bg = build()
        key = "live-multi"
        await svc.journeys.save(Journey(student_key=key, test_json=TEST_JSON, current_step=1))
        await chat(svc, bg, key, [
            "Em thích sắp xếp đồ đạc, phân loại xong xếp gọn thấy dễ chịu lắm.",
            "Dạ vâng, tuần này em sẽ hỏi mẹ với cô chủ nhiệm nhận xét về em ạ. Giờ em phải đi học thêm rồi.",
        ])
        log = await chat(svc, bg, key, ["Chào bạn, em quay lại rồi ạ."], start=T0 + timedelta(days=2))
        j = await svc.journeys.get(key)
        show_profile(j)
        print("\nsessions:", [(s.no, s.turns, s.summary) for s in j.sessions])
        assert [s.no for s in j.sessions] == [1, 2] and j.sessions[0].turns == 2
        assert j.sessions[0].summary and j.sessions[0].summary != "(buổi ngắn, chưa có tóm tắt)"
        assert any("buổi mới 2 (new_day)" in e for e in log[0].events) and j.appointments
        reply = log[0].reply.casefold()
        assert any(w in reply for w in ("mẹ", "cô", "nhận xét")), "should ask about the appointment"

    asyncio.run(main())
