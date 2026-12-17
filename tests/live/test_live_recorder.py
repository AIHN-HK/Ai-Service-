"""Live: the recorder fills profile slots with quotes that really are in the student's message."""

import asyncio
from datetime import timedelta

from app.schemas.journey import Journey
from app.services.companion import ho_so
from app.services.companion.recorder import TurnRecord
from app.services.companion.session import detect_session
from app.utils.text import quote_ok

from ._common import T0, build, live, show_profile

STUDENT = ("Em hay làm nhóm trưởng, lần gần nhất là bài thuyết trình Sử, em chia việc theo sở trường từng bạn. "
           "Mẹ em bảo em cẩn thận nhưng hơi khó tính. Tuần này em sẽ hỏi cô chủ nhiệm nhận xét về em.")


@live
def test_recorder_fills_slots_with_real_quotes():
    async def main():
        svc, _ = build()
        j = Journey(student_key="live-rec", current_step=1)
        detect_session(j, 1, T0, timedelta(hours=3))
        await svc.journeys.save(j)
        res = await svc.recorder.after_turn(TurnRecord(student_key="live-rec", session_no=1, turn=1,
                                                       previous_reply="Bạn hay làm gì ở lớp?", student_text=STUDENT,
                                                       reply="Lúc chia việc bạn dựa vào đâu?"))
        j = await svc.journeys.get("live-rec")
        show_profile(j)
        for u, why in res.dropped:
            print(f"x {u.o}: {u.text} ({why})")
        items = [i for v in j.slots.values() for i in v]
        assert len(items) >= 2 and all(quote_ok(i.quote, [STUDENT]) for i in items)
        assert set(j.slots) <= set(ho_so.slots())
        assert j.appointments and j.current_session.rolling_summary

    asyncio.run(main())
