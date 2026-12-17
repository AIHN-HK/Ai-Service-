"""Progress: per-step "solid" criteria computed by code from the profile."""

from app.schemas.journey import BasketCareer, Decision, ExperienceEntry, SchoolEntry, SmartRow
from app.services.companion import progress as P
from tests.unit.companion_fakes import add_slot, fill_step, journey


def test_step_one_needs_required_slots_with_minimum_counts():
    j = journey()
    miss = P.missing(j, 1)
    assert "Sở thích (cần 3, đang có 0)" in miss and "Tính cách" in miss and "Cảm nhận về kết quả Holland" in miss
    assert not any("Lo lắng" in m for m in miss)  # optional slot
    add_slot(j, "so_thich", "vẽ", "đọc")
    assert "Sở thích (cần 3, đang có 2)" in P.missing(j, 1)
    fill_step(j, 1)
    assert P.step_ready(j, 1) and P.missing(j, 1) == []


def test_step_two_basket_reason_and_career_form():
    j = journey()
    assert P.missing(j, 2) == ["rổ nghề cần 2-5 nghề (đang có 0)"]
    fill_step(j, 2)
    assert P.step_ready(j, 2)
    j.basket[0].ly_do_chon = ""
    j.basket[1].bieu_mau.pop("kho_khan_voi_toi")
    miss = P.missing(j, 2)
    assert "Giáo viên: chưa có Vì sao chọn nghề này" in miss
    assert "Kế toán: chưa có Khó khăn với tôi" in miss and "Kế toán: biểu mẫu nghề mới điền 7/11 mục (cần 6)" not in miss
    j.basket.append(BasketCareer(name="Luật sư", ly_do_chon="x", bieu_mau={"loi_the_voi_toi": "a",
                                                                           "kho_khan_voi_toi": "b"}))
    assert "Luật sư: biểu mẫu nghề mới điền 2/11 mục (cần 6)" in P.missing(j, 2)


def test_step_three_each_career_needs_a_school_with_cutoff():
    j = journey()
    assert P.missing(j, 3) == ["chưa có rổ nghề để tìm trường"]
    fill_step(j, 2)
    j.schools.entries = [SchoolEntry(career="giáo viên", school_name="ĐHSP", cutoff_scores="27"),
                         SchoolEntry(career="Kế toán", school_name="NEU")]
    assert P.missing(j, 3) == ["chưa có trường kèm điểm chuẩn cho: Kế toán"]
    fill_step(j, 3)
    assert P.step_ready(j, 3)


def test_step_four_needs_scored_experience_and_decision():
    j = journey()
    assert len(P.missing(j, 4)) == 2
    j.experience.entries = [ExperienceEntry(career="Giáo viên", tasks_done="dạy em")]
    j.quyet_dinh = Decision(nghe="Giáo viên")
    assert P.missing(j, 4) == ["chưa có trải nghiệm nào ghi việc đã làm và tự chấm điểm"]
    j.experience.entries[0].fit_score = 7
    assert P.step_ready(j, 4)


def test_step_five_smart_plan():
    j = journey()
    miss = P.missing(j, 5)
    assert any(m.startswith("kế hoạch chưa có: Ước mơ") for m in miss)
    assert "kế hoạch cần ít nhất 5 hoạt động (đang có 0)" in miss
    fill_step(j, 5)
    assert P.step_ready(j, 5) and P.can_finish(j)
    j.plan.rows[1] = SmartRow(nhom="trai_nghiem", cu_the="Đi theo cô giáo một ngày")
    miss = P.missing(j, 5)
    assert "kế hoạch chưa có hoạt động nhóm: Phát triển kỹ năng mềm" in miss
    assert "1 hoạt động chưa đủ 5 cột S, M, A, R, T" in miss


def test_steps_view_statuses():
    j = journey(current_step=2)
    fill_step(j, 1)
    view = {s["step"]: s for s in P.steps_view(j)}
    assert view[1]["status"] == "solid" and view[1]["missing"] == []
    assert view[2]["status"] == "in_progress" and view[2]["current"]  # current step, nothing yet
    assert view[3]["status"] == "not_started" and view[3]["status_label"] == "chưa"
    j.experience.entries = [ExperienceEntry(career="Giáo viên")]
    assert P.step_status(j, 4) == "in_progress" and P.has_data(j, 4)


def test_steps_zero_and_six_have_nothing_missing():
    j = journey()
    assert P.missing(j, 0) == [] and P.missing(j, 6) == [] and not P.can_finish(j)
