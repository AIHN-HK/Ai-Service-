"""Agent tools: step changes, decision, basket, career map, forms, appointments, search in past sessions."""

import pytest

from app.schemas.conversation import StoredMessage
from app.schemas.journey import BasketCareer, SchoolEntry, SmartPlan, SmartRow
from app.services.companion import tools as T
from app.services.knowledge import career_map
from tests.unit.companion_fakes import add_slot, at, ctx_for, fill_step, journey


def test_step_zero_only_opens_step_one():
    ctx = ctx_for(journey())
    assert "chỉ sang được bước 1" in T._chuyen_buoc(ctx, 2)
    assert "Đã chuyển sang bước 1. Hiểu bản thân" in T._chuyen_buoc(ctx, 1)
    assert ctx.journey.current_step == 1 and ctx.events == ["sang bước 1"]


def test_forward_one_step_ready_or_early():
    j = journey(current_step=1)
    ctx = ctx_for(j)
    out = T._chuyen_buoc(ctx, 2)
    assert "dù bước 1 còn thiếu" in out and "Sở thích" in out and j.current_step == 2
    assert "sớm" in ctx.events[-1] and "sớm" in j.log[-1]
    fill_step(j, 2)
    assert T._chuyen_buoc(ctx, 3) == "Đã chuyển sang bước 3. Hiểu trường đào tạo." and j.current_step == 3


def test_no_skipping_forward_but_back_any_time():
    j = journey(current_step=2)
    ctx = ctx_for(j)
    assert "Đi từng bước một" in T._chuyen_buoc(ctx, 4) and j.current_step == 2
    assert "Đã quay lại bước 1" in T._chuyen_buoc(ctx, 1) and j.current_step == 1
    assert "Đang ở bước 1 rồi" in T._chuyen_buoc(ctx, 1)
    assert "từ 1 đến 6" in T._chuyen_buoc(ctx, 0) and "từ 1 đến 6" in T._chuyen_buoc(ctx, 9)


def test_journey_is_done_only_with_a_solid_plan():
    j = journey(current_step=5)
    ctx = ctx_for(j)
    assert "Chưa thể khép lại" in T._chuyen_buoc(ctx, 6) and j.current_step == 5
    fill_step(j, 5)
    assert "Đã khép lại hành trình" in T._chuyen_buoc(ctx, 6) and j.done


def test_record_decision():
    j = journey(basket=[BasketCareer(name="Giáo viên")])
    ctx = ctx_for(j)
    assert "Cần tên nghề" in T._record_decision(ctx, "  ")
    out = T._record_decision(ctx, "giáo viên", " ĐHSP ", "thích dạy em")
    assert "Đã ghi quyết định: giáo viên, trường ĐHSP." == out
    assert j.quyet_dinh.truong == "ĐHSP" and j.quyet_dinh.source == "chat" and j.quyet_dinh.session_no == 1
    assert "chưa có trong rổ" in T._record_decision(ctx, "Kế toán")


def test_career_map_and_basket_have_no_gate():
    ctx = ctx_for(journey())  # step 0, nothing unlocked: still allowed
    assert "khối ngành" in T._lookup_career_map(ctx, holland_group="S")
    assert "Cần một trong" in T._lookup_career_map(ctx)
    assert "Không nhận ra" in T._lookup_career_map(ctx, holland_group="Z?")
    j = ctx.journey
    name = career_map.all_career_names()[0]
    out = T._update_career_basket(ctx, "add", name.lower())
    assert "Đã thêm" in out and j.basket[0].name == name and j.basket[0].on_map
    assert "đã có" in T._update_career_basket(ctx, "add", name)
    assert "không có trên bản đồ" in T._update_career_basket(ctx, "add", "Nghề tự nghĩ ra")
    for i in range(3):
        T._update_career_basket(ctx, "add", f"Nghề riêng {i}")
    assert "đã đủ 5" in T._update_career_basket(ctx, "add", "Nghề thứ sáu")
    assert "Đã bỏ" in T._update_career_basket(ctx, "remove", name.upper())
    assert "Rổ không có" in T._update_career_basket(ctx, "remove", name)


def test_read_forms_shows_career_form_schools_and_smart_plan():
    j = journey()
    j.basket = [BasketCareer(name="Giáo viên", ly_do_chon="thích dạy", bieu_mau={"muc_luong": "8-12 triệu"})]
    j.schools.entries = [SchoolEntry(career="Giáo viên", school_name="ĐHSP", cutoff_scores="27")]
    j.plan = SmartPlan(cam_ket="Sư phạm Toán", rows=[SmartRow(nhom="ky_nang_mem", cu_the="Thuyết trình",
                                                              nguon_luc=["nha_truong", "gia_dinh"])])
    ctx = ctx_for(j)
    out = T._read_student_forms(ctx)
    assert "Giáo viên (lý do chọn: thích dạy):\n- Mức lương: 8-12 triệu" in out
    assert "ĐHSP (nghề Giáo viên)" in out and "điểm chuẩn: 27" in out
    assert "Cam kết: Sư phạm Toán" in out and "[Phát triển kỹ năng mềm] Thuyết trình" in out
    assert "nguồn lực: Nhà trường, Gia đình" in out
    assert "Biểu mẫu trải nghiệm nghề (bước 4)\n(chưa điền)" in out
    only = T._read_student_forms(ctx, "schools")
    assert "ĐHSP" in only and "Kế hoạch SMART" not in only


def test_read_journey_shows_slots_with_quotes():
    j = journey(current_step=1)
    add_slot(j, "so_thich", "vẽ")
    add_slot(j, "uoc_mo", "mở studio", edited=True)
    j.basket = [BasketCareer(name="Họa sĩ", bieu_mau={"kho_khan_voi_toi": "ngại bán tranh"})]
    out = T._read_journey(ctx_for(j))
    assert "Bước hiện tại: 1. Hiểu bản thân" in out and '- vẽ (buổi 1, lượt 1: "vẽ")' in out
    assert "mở studio (bạn ấy tự ghi/sửa" in out and "khó khăn: ngại bán tranh" in out
    assert "Chưa ghi gì" in T._read_journey(ctx_for(journey()))


def test_appointments_and_sources():
    ctx = ctx_for(journey())
    assert "[1]" in T._record_appointment(ctx, " hỏi mẹ nhận xét ")
    assert "[2]" in T._record_appointment(ctx, "điền biểu mẫu trường")
    a = ctx.journey.appointments[0]
    assert a.text == "hỏi mẹ nhận xét" and a.turn == 1 and a.by == "agent" and len(ctx.events) == 2
    assert "Tuyensinh247" in T._self_research_sources(ctx, "điểm chuẩn trường")


@pytest.mark.asyncio
async def test_search_past_sessions_excludes_current():
    j = journey()
    ctx = ctx_for(j)
    j.current_session.no = 2
    await ctx.messages.add([
        StoredMessage(student_key="user-1", chat_session_id=1, session_no=1, turn=3, role="student",
                      content="Mẹ em nói em hợp làm cô giáo vì kiên nhẫn", created_at=at()),
        StoredMessage(student_key="user-1", chat_session_id=1, session_no=2, turn=1, role="student",
                      content="mẹ em nói hôm nay mưa", created_at=at(days=1)),
        StoredMessage(student_key="user-2", chat_session_id=9, session_no=1, turn=1, role="student",
                      content="mẹ nói cô giáo", created_at=at()),
    ])
    out = await T._search_past_sessions(ctx, "mẹ nói gì về cô giáo")
    assert "buổi 1, lượt 3, bạn ấy: Mẹ em nói" in out and "mưa" not in out and out.count("\n- ") == 0
    assert "Không tìm thấy" in await T._search_past_sessions(ctx, "bóng đá")
