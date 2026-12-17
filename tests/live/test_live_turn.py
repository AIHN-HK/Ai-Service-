"""Live: the first real turn (step 0): after the fixed welcome, answers and asks whether the student is ready."""

import asyncio

from app.services.companion.companion_service import TurnRequest

from ._common import T0, TEST_JSON, build, live, show


@live
def test_first_turn_streams_and_saves():
    async def main():
        svc, _ = build(recorder=False)
        deltas = []
        async for d in svc.stream_turn(TurnRequest(student_key="live-1", chat_session_id=1, now=T0,
                                                   text="Ứng dụng này giúp em được gì ạ?", test_json=TEST_JSON)):
            if isinstance(d, str):  # tool calls are streamed too
                deltas.append(d)
        show(svc.last)
        assert len(deltas) > 1 and "".join(deltas).strip() == svc.last.reply
        assert svc.last.first_token_s is not None and svc.last.first_token_s < 15
        j = await svc.journeys.get("live-1")
        assert j.current_session.turns == 1 and len(await svc.messages.list_session("live-1", 1)) == 2
        assert j.current_step == 0 and "?" in svc.last.reply  # still step 0, ends by asking if ready

    asyncio.run(main())
