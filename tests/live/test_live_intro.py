"""Live: step 0 -> 1 only when the student says they are ready (tool chuyen_buoc)."""

import asyncio

from ._common import build, chat, live


@live
def test_ready_moves_to_step_one():
    async def main():
        svc, bg = build(recorder=False)
        log = await chat(svc, bg, "live-intro", [
            "Mình nói chuyện với nhau mấy buổi thì xong ạ?",
            "Dạ em sẵn sàng rồi, bắt đầu thôi ạ.",
        ])
        j = await svc.journeys.get("live-intro")
        assert log[0].step == 0 and not any(t.startswith("chuyen_buoc") for t in log[0].tools)
        assert j.current_step == 1 and any(t.startswith("chuyen_buoc") for t in log[1].tools)

    asyncio.run(main())
