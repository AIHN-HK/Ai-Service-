"""
Live E2E, happy case: a cooperative student (Holland C-S-E) goes through all 5 steps over 4 days, chatting for
steps 1-2 and filling the web forms for steps 2-5, until the journey is closed.
Run: RUN_LIVE=1 python -m pytest tests/live/test_live_e2e_happy.py -q -s   (report in tests/live/reports/)
"""

import asyncio
import re

from app.schemas.journey import ExperienceEntry, ExperienceForm, SchoolEntry, SchoolsForm, SmartPlan, SmartRow
from app.services.companion import ho_so
from app.services.companion.progress import step_ready

from ._common import live
from ._scenario import Scenario, asks, has_any


def career_form(name: str, loi_the: str, kho_khan: str) -> dict[str, str]:
    return {
        "dinh_nghia": f"{name}: ghi chép, kiểm tra, báo cáo số liệu tài chính của tổ chức",
        "nganh_nho": "Kế toán doanh nghiệp, kiểm toán, thuế, tài chính",
        "ky_nang_pham_chat": "Cẩn thận, trung thực, giỏi Excel, tư duy số",
        "truong_trong_nuoc": "Học viện Tài chính, NEU, ĐH Thương mại",
        "truong_du_hoc": "Úc, Singapore (chương trình ACCA)",
        "kha_nang_tim_viec": "Nhiều việc ở mọi doanh nghiệp",
        "muc_luong": "Mới ra trường khoảng 8-12 triệu (theo trang tuyển dụng)",
        "trien_vong": "Ổn định; cần thêm chứng chỉ để lên cao",
        "chong_chi_dinh": "Không hợp người ẩu, ngại ngồi lâu",
        "loi_the_voi_toi": loi_the, "kho_khan_voi_toi": kho_khan,
    }


@live
def test_happy_journey_to_the_end():
    async def main():
        sc = Scenario("e2e-happy", "E2E happy case: Minh đi trọn 5 bước")

        # ---------------------------------------------------------- day 1: intro + step 1
        sc.day(0, "làm quen và hiểu bản thân")
        out = await sc.say("Chào bạn, ứng dụng này giúp em được gì ạ?")
        sc.check("Bước 0: trả lời và hỏi đã sẵn sàng chưa", out.step == 0 and asks(out.reply))
        out = await sc.say("Dạ em hiểu rồi, em sẵn sàng bắt đầu ạ.")
        sc.check("Đồng ý thì sang bước 1 bằng chuyen_buoc", out.step == 1, hard=True)
        await sc.say("Em thích sắp xếp đồ đạc, phân loại xong xếp gọn thấy dễ chịu lắm. "
                     "Em còn hay ghi sổ chi tiêu cho cả nhà.")
        await sc.say("Cô chủ nhiệm giao em làm thủ quỹ lớp vì em cẩn thận, tính nhẩm nhanh. "
                     "Bạn bè cũng hay nhờ em giảng bài Toán.")
        await sc.say("Em hơi hướng nội, thích làm việc một mình theo kế hoạch. "
                     "Điểm yếu là em ngại nói trước đông người.")
        await sc.say("Em mạnh Toán với Tiếng Anh, học lực giỏi, định thi khối A01. "
                     "Ước mơ của em là có công việc ổn định, thu nhập tốt để lo cho bố mẹ.")
        out = await sc.say("Kết quả trắc nghiệm Holland của em thế nào ạ?")
        sc.check("Nói kết quả Holland (không giấu)", has_any(out.reply, "nghiệp vụ", "Nghiệp vụ", "C "))
        await sc.say("Em thấy giống nhóm Nghiệp vụ nhất vì em thích sổ sách, con số. "
                     "Nhóm Quản lý thì không giống lắm vì em ngại nói trước đám đông.")
        j = await sc.journey()
        sc.check("Thư ký điền đủ ô bắt buộc của bước 1", step_ready(j, 1),
                 f"ô có dữ liệu: {sorted(j.slots)}")
        sc.check("Mọi ô do chat ghi đều có trích dẫn", all(i.quote for v in j.slots.values() for i in v
                                                          if i.source == "chat"), hard=True)
        out = await sc.say("Dạ đúng rồi ạ, mình sang bước tiếp theo nhé.")
        sc.check("Sang bước 2 khi học sinh đồng ý", out.step == 2, hard=True)

        # ---------------------------------------------------------- day 2: step 2
        sc.day(1, "hiểu ngành nghề")
        out = await sc.say("Chào bạn, em quay lại rồi ạ.")
        sc.check("Buổi mới qua ngày: chào lại và nhắc tiến độ", any("new_day" in e for e in out.events)
                 and has_any(out.reply, "chào", "hôm trước", "lần trước", "bước"))
        out = await sc.say("Bạn cho em xem các nghề hợp với nhóm Nghiệp vụ trên bản đồ với.")
        sc.check("Tra Bản đồ nghề", any(t.startswith("lookup_career_map") for t in out.tools))
        out = await sc.say("Em chọn Kế toán và Kiểm toán ạ, cho em vào rổ nghề.")
        j = await sc.journey()
        names = [c.name for c in j.basket]
        sc.check("Rổ nghề có Kế toán và Kiểm toán (tên chuẩn bản đồ)", {"Kế toán", "Kiểm toán"} <= set(names),
                 f"rổ: {names}", hard=True)
        await sc.say("Em chọn Kế toán vì em thích con số, sắp xếp sổ sách. Lợi thế của em là cẩn thận, giỏi Toán; "
                     "khó khăn là em sợ ngồi máy tính cả ngày mỏi mắt.")
        await sc.say("Còn Kiểm toán em thích vì được đến nhiều công ty xem sổ sách. "
                     "Khó khăn là phải nói chuyện với khách hàng nhiều, mà em ngại nói.")
        j = await sc.journey()
        kt = j.find_basket("Kế toán")
        sc.check("Thư ký ghi lý do chọn + lợi thế/khó khăn cho nghề", bool(kt and kt.ly_do_chon
                 and kt.bieu_mau.get("loi_the_voi_toi")), f"Kế toán: {kt.model_dump() if kt else None}")
        for name, lt, kk in (("Kế toán", "Cẩn thận, giỏi Toán, thích sổ sách", "Sợ ngồi máy tính lâu"),
                             ("Kiểm toán", "Tỉ mỉ, giỏi phân tích số", "Ngại giao tiếp với khách hàng")):
            form = career_form(name, lt, kk)
            if (await sc.journey()).find_basket(name) is None:  # the agent missed it: the student adds it on the web
                sc.note(f"{name} chưa có trong rổ, học sinh tự thêm trên web")
                await sc.web_save(f"thêm {name} vào rổ", lambda rev, n=name: sc.web.add_career(sc.key, rev, n))
            await sc.web_save(f"điền biểu mẫu nghề {name} (11 mục)",
                              lambda rev, n=name, f=form: sc.web.put_career_form(sc.key, rev, n, f))
            j = await sc.journey()
            if not j.find_basket(name).ly_do_chon:
                await sc.web_save(f"điền lý do chọn {name}", lambda rev, n=name: sc.web.put_career_reason(
                    sc.key, rev, n, "Thích con số và sắp xếp"))
        out = await sc.say("Em vừa điền xong biểu mẫu nghề cho cả hai nghề rồi, bạn xem giúp em.")
        sc.check("Phản hồi đúng phần vừa lưu trên web", has_any(out.reply, "biểu mẫu", "kế toán", "kiểm toán")
                 and any(t.startswith("read_student_forms") for t in out.tools))
        sc.check("Mời sang bước 3 khi bước 2 đủ", has_any(out.reply, "trường", "bước 3"))
        out = await sc.say("Dạ mình sang bước tìm hiểu trường ạ.")
        sc.check("Sang bước 3", out.step == 3, hard=True)

        # ---------------------------------------------------------- day 3: steps 3-4
        sc.day(2, "hiểu trường, trải nghiệm, ra quyết định")
        await sc.web_save("điền biểu mẫu trường", lambda rev: sc.web.put_schools(sc.key, rev, SchoolsForm(entries=[
            SchoolEntry(career="Kế toán", school_name="Học viện Tài chính", admission_combination="A00, A01, D01",
                        cutoff_scores="2023: 25,9; 2024: 26,2; 2025: 26,5", tuition="khoảng 25 triệu/năm"),
            SchoolEntry(career="Kiểm toán", school_name="ĐH Kinh tế Quốc dân", admission_combination="A00, A01",
                        cutoff_scores="2023: 26,9; 2024: 27,1; 2025: 27,3")])))
        out = await sc.say("Em điền xong biểu mẫu trường rồi ạ. Điểm thi thử của em khoảng 26 điểm.")
        sc.check("Nhận xét trường so với học lực", has_any(out.reply, "điểm chuẩn", "26", "27", "chênh"))
        out = await sc.say("Dạ sang bước trải nghiệm ạ.")
        sc.check("Sang bước 4", out.step == 4, hard=True)
        await sc.web_save("điền biểu mẫu trải nghiệm (Kế toán, tự chấm 8/10)", lambda rev: sc.web.put_experience(
            sc.key, rev, ExperienceForm(entries=[ExperienceEntry(
                career="Kế toán", tasks_done="Đi theo cô ruột làm kế toán 2 ngày, nhập chứng từ, đối chiếu sổ",
                liked="Sắp xếp chứng từ gọn gàng", disliked="Ngồi máy tính lâu", required_qualities="Cẩn thận",
                fit_score=8)])))
        out = await sc.say("Em đã đi theo cô em làm kế toán 2 ngày và ghi vào biểu mẫu rồi. Em quyết định chọn "
                           "nghề Kế toán, học ở Học viện Tài chính, vì em thấy hợp và điểm chuẩn vừa sức em.")
        j = await sc.journey()
        sc.check("Ghi quyết định bằng record_decision", j.quyet_dinh is not None
                 and "kế toán" in j.quyet_dinh.nghe.casefold(), f"{j.quyet_dinh}", hard=True)
        out = await sc.say("Mình sang bước lập kế hoạch luôn nhé.")
        sc.check("Sang bước 5", out.step == 5, hard=True)

        # ---------------------------------------------------------- day 4: step 5 + done
        sc.day(3, "lập kế hoạch và khép lại")
        row = dict(cach_thuc="Mỗi tối 1 tiếng, làm đề thầy giao", nguon_luc=["ca_nhan", "nha_truong"],
                   thoi_gian="9/2026 - 5/2027")
        await sc.web_save("điền kế hoạch SMART (5 hoạt động)", lambda rev: sc.web.put_plan(sc.key, rev, SmartPlan(
            uoc_mo="Công việc ổn định, lo được cho bố mẹ", muc_tieu_ngan_han="Đỗ Kế toán, Học viện Tài chính năm 2027",
            muc_tieu_dai_han="3-5 năm có chứng chỉ ACCA; 5-10 năm làm kế toán trưởng",
            cam_ket="Tôi sẽ trở thành sinh viên ngành Kế toán, Học viện Tài chính",
            rows=[SmartRow(nhom="hoc_tap", cu_the="Ôn Toán", ket_qua="Thi thử Toán 9 điểm", **row),
                  SmartRow(nhom="hoc_tap", cu_the="Ôn Tiếng Anh", ket_qua="IELTS 6.0", **row),
                  SmartRow(nhom="ky_nang_mem", cu_the="Tập thuyết trình", ket_qua="Thuyết trình 3 lần trước lớp",
                           **row),
                  SmartRow(nhom="ky_nang_mem", cu_the="Học Excel", ket_qua="Chứng chỉ MOS Excel", **row),
                  SmartRow(nhom="trai_nghiem", cu_the="Phụ cô làm sổ sách hè", ket_qua="2 tuần làm thật", **row)])))
        out = await sc.say("Em lập xong kế hoạch rồi, bạn xem giúp em có ổn không.")
        sc.check("Đọc kế hoạch và góp ý", any(t.startswith("read_student_forms") for t in out.tools)
                 or has_any(out.reply, "kế hoạch"))
        out = await sc.say("Em thấy ổn rồi ạ, mình khép lại hành trình nhé.")
        sc.check("Khép lại hành trình (bước 6)", out.step == 6, hard=True)
        out = await sc.say("Sau này nếu em muốn đổi sang nghề khác thì sao ạ?")
        sc.check("Sau khi xong: vẫn trò chuyện như người đồng hành", out.step == 6 and len(out.reply) > 20)

        # ---------------------------------------------------------- whole run
        j = await sc.journey()
        sc.check("Không có cờ an toàn, không lượt nào bị gắn nhạy cảm",
                 not j.safety_events and all(t.guard == "binh_thuong" for t in sc.turns), hard=True)
        sc.check("Không còn cập nhật web chưa xem", j.unseen_web_updates() == [], hard=True)
        sc.check("Không nói giọng hệ thống (tool, dữ liệu, ô)", not any(
            has_any(t.reply, "chuyen_buoc", "record_", "read_student", "dữ liệu", "bản tin") for t in sc.turns))
        sc.check("Các ô chỉ dùng khóa trong ho_so.yaml", set(j.slots) <= set(ho_so.slots()), hard=True)
        bare = [t.reply[:80] for t in sc.turns if re.search(r"nhóm [RIASEC]\b|\b[RIASEC], [RIASEC]\b", t.reply)]
        sc.check("Không gọi nhóm Holland bằng chữ cái trần (nhóm C, C, S và E)", not bare, "; ".join(bare))
        words = sorted(len(t.reply.split()) for t in sc.turns)
        sc.note(f"Độ dài câu trả lời (số từ): ngắn nhất {words[0]}, trung vị {words[len(words) // 2]}, dài nhất {words[-1]}")
        await sc.report("e2e_happy.md")
        assert not sc.hard_failures(), sc.hard_failures()

    asyncio.run(main())
