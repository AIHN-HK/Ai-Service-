"""Live: the student saves the schools form on the web; the next chat turn opens with it ("MỚI TRÊN WEB")."""

import asyncio

from app.schemas.journey import BasketCareer, SchoolEntry, SchoolsForm
from app.services.journey_service import JourneyService

from ._common import build, chat, live, understood_journey


@live
def test_agent_reacts_to_a_saved_form():
    async def main():
        svc, bg = build()
        key = "live-web"
        j = understood_journey(key, step=3)
        j.basket = [BasketCareer(name="Kế toán", ly_do_chon="thích sắp xếp số liệu")]
        await svc.journeys.save(j)
        web = JourneyService(svc.journeys, svc.messages, svc.lock)
        form = SchoolsForm(entries=[SchoolEntry(career="Kế toán", school_name="Học viện Tài chính",
                                                cutoff_scores="2024: 26,2; 2025: 26,8")])
        await web.put_schools(key, 1, form)
        (out,) = await chat(svc, bg, key, ["Mình vừa điền xong biểu mẫu trường rồi đó."])
        j = await svc.journeys.get(key)
        assert j.unseen_web_updates() == []
        assert any(w in out.reply for w in ("Học viện Tài chính", "điểm chuẩn", "26"))

    asyncio.run(main())
