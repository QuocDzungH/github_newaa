"""Kiểm thử nghiệp vụ nhiều người dùng: đăng nhập, quyền, kỳ lịch, điều chỉnh sau chốt, yêu cầu nghỉ, đổi ca."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from app import domain as dm
from app import store


def test_seed_has_periods_requests_and_notice(db):
    ps = dm.periods("san")
    assert [p.status for p in ps] == ["draft", "locked", "locked"]
    assert dm.default_view_period("san").has(dm.today())
    assert dm.leaves("san", status="pending")
    assert dm.swaps("san", status="wait_peer") and dm.swaps("san", status="wait_mgr")
    assert dm.notices("san", "NV3")
    assert store.rows("SELECT * FROM vacancy WHERE filled=0")


def test_login_lockout_and_unlock(db):
    assert dm.login("nv3.demo", "demo")[0] is not None
    for _ in range(dm.MAX_FAILS):
        acc, err = dm.login("nv3.demo", "sai")
    assert acc is None and "khóa" in err
    assert dm.login("nv3.demo", "demo")[0] is None
    dm.unlock_account("admin.demo", "nv3.demo")
    assert dm.login("nv3.demo", "demo")[0] is not None


def test_permissions_checked_on_server(db):
    lid = dm.leaves("san", status="pending")[0]["id"]
    with pytest.raises(dm.Denied):
        dm.decide_leave("nv3.demo", lid, True)
    with pytest.raises(dm.Denied):
        dm.create_account("ddt.demo", "x.demo", "X")
    with pytest.raises(dm.Denied):
        dm.submit_leave("nv6.demo", "san", "NV3", dm.today() + timedelta(days=40),
                        dm.today() + timedelta(days=40), "P", "")


def test_admin_account_password_shown_once_and_assign(db):
    pw = dm.create_account("admin.demo", "nv13.demo", "Điều dưỡng NV13 (giả lập)")
    assert dm.login("nv13.demo", pw)[0] is not None
    dm.assign("admin.demo", "nv13.demo", "san", dm.XEM, "NV1")
    with pytest.raises(dm.UserError):
        dm.assign("admin.demo", "nv6.demo", "san", dm.XEM, "NV1")     # mã đã gán cho người khác
    new = dm.reset_password("admin.demo", "nv13.demo")
    assert dm.login("nv13.demo", pw)[0] is None and dm.login("nv13.demo", new)[0] is not None


def test_fill_vacancy_after_lock_notifies(db):
    v = store.rows("SELECT * FROM vacancy WHERE filled=0")[0]
    p = dm.period(v["period"])
    doc = dm.load_doc(p.id)
    c = dm.candidates(doc, v["day"], v["shift"], exclude={v["left_staff"]})
    assert c and c[0].new_errors == []
    who = dm.fill_vacancy("ddt.demo", v["id"], c[0].staff)
    assert c[0].staff in who
    assert dm.load_doc(p.id).grid[(c[0].staff, v["day"])] == v["shift"]
    assert (c[0].staff, v["day"]) in dm.adjusted(p.id)
    assert any("Lịch của bạn đã thay đổi" in n["text"] for n in dm.notices("san", c[0].staff))


def test_change_that_breaks_rules_needs_confirm(db):
    p = dm.default_view_period("san")
    doc = dm.load_doc(p.id)
    i = next(i for i in range(p.n) if p.day(i) > dm.today() and doc.grid.get(("NV1", i)) == "D")
    with pytest.raises(dm.NeedConfirm):
        dm.apply_after_lock("ddt.demo", p.id, [("NV1", i, "D", None)], "thử")
    dm.apply_after_lock("ddt.demo", p.id, [("NV1", i, "D", None)], "thử", confirm=True)
    assert dm.load_doc(p.id).grid.get(("NV1", i)) is None


def test_past_days_are_locked(db):
    p = dm.default_view_period("san")
    with pytest.raises(dm.UserError):
        dm.apply_after_lock("ddt.demo", p.id, [("NV1", 0, None, "P")], "thử", confirm=True)


def test_swap_flow_peer_then_manager(db):
    r = dm.swaps("san", status="wait_peer")[0]
    acc = next(a["username"] for a in dm.assignments() if a["staff"] == r["to_staff"])
    dm.answer_swap(acc, r["id"], True)
    msg = dm.decide_swap("ddt.demo", r["id"], True, confirm=True)
    assert "Đã áp dụng" in msg
    p = dm.period(r["period"])
    assert dm.load_doc(p.id).grid.get((r["to_staff"], p.idx(r["give_d"]))) == "D"
    assert dm.swaps("san", id=r["id"])[0]["status"] == "approved"
    assert dm.swap_slip(dm.swaps("san", id=r["id"])[0])[:2] == b"PK"


def test_leave_request_late_label_and_approval_into_draft(db):
    draft = next(p for p in dm.periods("san") if not p.locked)
    d = draft.start + timedelta(days=3)
    late = dm.submit_leave("nv3.demo", "san", "NV3", d, d, "P", "Về quê")
    assert late == (dm.today() > dm.leave_deadline(d))
    with pytest.raises(dm.UserError):
        dm.submit_leave("nv3.demo", "san", "NV3", d, d, "P", "trùng")
    lid = dm.leaves("san", "NV3", "pending")[0]["id"]
    dm.decide_leave("ddt.demo", lid, True)
    assert dm.load_doc(draft.id).grid[("NV3", draft.idx(d))] == "P"


def test_leave_warnings_and_lock_flow(db):
    r = next(x for x in dm.leaves("san", status="pending") if x["staff"] == "NV8")
    assert any("thiếu người" in w for w in dm.leave_warnings(r))
    draft = next(p for p in dm.periods("san") if not p.locked)
    if dm.errors(dm.load_doc(draft.id)):
        with pytest.raises(dm.NeedConfirm):
            dm.lock("ddt.demo", draft.id)
    dm.lock("ddt.demo", draft.id, confirm_errors=True)
    assert dm.period(draft.id).locked
    with pytest.raises(dm.UserError):
        dm.unlock("ddt.demo", draft.id, "  ")
    dm.unlock("ddt.demo", draft.id, "Khoa đổi định biên")
    assert not dm.period(draft.id).locked


def test_replan_and_overtime_and_ics(db):
    p = dm.default_view_period("san")
    doc = dm.load_doc(p.id)
    d0 = dm.today() + timedelta(days=5)
    ch = dm.replan(doc, p, "NV10", d0, d0 + timedelta(days=3), "B")
    assert ch and all(c[0] != "NV10" or c[3] == "B" for c in ch)
    ps, ot = dm.overtime("san")
    assert len(ps) == 2 and len(ot["NV3"]) == 2
    assert dm.ics("san", "NV3").startswith(b"BEGIN:VCALENDAR")


def test_create_period_rejects_overlap(db):
    p = dm.periods("san")[0]
    with pytest.raises(dm.UserError):
        dm.create_synthetic_period("ddt.demo", "san", p.start, p.end)
    pid = dm.create_next_period("ddt.demo", "san")
    assert dm.period(pid).start == p.end + timedelta(days=1)
    assert isinstance(dm.period(pid).start, date)


def test_every_dept_has_its_own_ruleset(db):
    ids = {d["id"] for d in dm.depts()}
    assert {"san", "nhi", "noi", "ngoai", "hstc", "capcuu"} <= ids
    rss = {r["id"]: r for r in dm.svc.rulesets()}
    assert not rss["khoa_san_dieu_duong"]["template"] and rss["mau_dieu_duong_noi_tru"]["template"]
    assert dm.dept_ruleset("san")["id"] == "khoa_san_dieu_duong"
    assert dm.dept_ruleset("noi")["simulated"] and dm.dept_ruleset("noi")["unconfirmed"]
    # lịch của khoa mang đúng bộ quy tắc của khoa đó
    p = dm.periods("san")[0]
    assert dm.load_doc(p.id).ruleset_path.endswith("khoa_san_dieu_duong.json")
    pid = dm.create_next_period("ddk.demo", "noi")
    doc = dm.load_doc(pid)
    assert doc.ruleset_path.endswith("khoa_noi_gia_lap.json")
    assert "NỘI TỔNG HỢP" in doc.layout.dept
    # người xếp lịch khoa này không làm được việc ở khoa khác
    with pytest.raises(dm.Denied):
        dm.create_next_period("ddk.demo", "san")


def test_admin_changes_dept_ruleset(db):
    with pytest.raises(dm.UserError):
        dm.add_dept("admin.demo", "Khoa Mắt (giả lập)", "khong_co_file")
    did = dm.add_dept("admin.demo", "Khoa Mắt (giả lập)", "mau_dieu_duong_noi_tru")
    assert dm.dept_ruleset(did)["template"]
    dm.set_dept_ruleset("admin.demo", did, "khoa_san_dieu_duong")
    assert not dm.dept_ruleset(did)["template"]
    with pytest.raises(dm.Denied):
        dm.set_dept_ruleset("ddt.demo", did, "mau_dieu_duong_noi_tru")
    # cách ghi cũ trong dữ liệu demo bản trước vẫn đọc được
    assert dm.svc.ruleset_path("khoa_san_dieu_duong v2").endswith("khoa_san_dieu_duong.json")
    assert dm.svc.ruleset_path("../../etc/passwd") == str(dm.svc.DEFAULT_RULESET)
    ov = dm.dept_overview("san")
    assert ov["current"] is not None and ov["xep"] >= 1


def test_simulated_rulesets_differ_and_old_demo_data_upgrades(db):
    rss = {r["id"]: r for r in dm.svc.rulesets()}
    sim = [r for r in rss.values() if r["simulated"]]
    assert len(sim) == 7 and all(r["diff"] for r in sim)
    cov = {rid: dm.svc.ruleset(dm.svc.ruleset_path(rid))["coverage"] for rid in rss}
    assert cov["khoa_noi_gia_lap"]["N_per_day"] == 3 and cov["khoa_ngoai_gia_lap"]["CN_per_day"] == 0
    assert not dm.svc.ruleset(dm.svc.ruleset_path("khoa_capcuu_gia_lap"))["hard_rules"]["tier_substitution"]
    # dữ liệu demo bản cũ: khoa giả lập còn gắn bộ cũ thì được chuyển sang bộ giả lập; khoa quản trị đã đổi thì giữ
    store.run("UPDATE dept SET ruleset='khoa_san_dieu_duong v2' WHERE id='nhi'")
    store.run("UPDATE dept SET ruleset='mau_dieu_duong_noi_tru' WHERE id='noi'")
    store.run("UPDATE dept SET ruleset='khoa_san_dieu_duong' WHERE id='hstc'")
    dm._add_demo_depts()
    assert dm.dept_ruleset("nhi")["id"] == "khoa_nhi_gia_lap"
    assert dm.dept_ruleset("noi")["id"] == "khoa_noi_gia_lap"
    assert dm.dept_ruleset("hstc")["id"] == "khoa_san_dieu_duong"


def test_staff_preferences_rules(db):
    draft = next(p for p in dm.periods("san") if not p.locked)
    locked = dm.default_view_period("san")
    seeded = dm.prefs("san", p=draft)
    assert seeded and all(r["day_d"] >= draft.start for r in seeded)
    n3 = len(dm.prefs("san", "NV3", draft))
    d = draft.day(20)
    dm.submit_pref("nv3.demo", "san", "NV3", d, "OFF", "Việc nhà")
    dm.submit_pref("nv3.demo", "san", "NV3", d, "NO_N")                 # gửi lại cùng ngày: thay, không thêm
    mine = dm.prefs("san", "NV3", draft)
    assert len(mine) == n3 + 1 and next(r for r in mine if r["day_d"] == d)["kind"] == "NO_N"
    with pytest.raises(dm.Denied):
        dm.submit_pref("nv6.demo", "san", "NV3", d, "OFF")              # không gửi hộ người khác
    with pytest.raises(dm.UserError):
        dm.submit_pref("nv3.demo", "san", "NV3", locked.end, "OFF")      # kỳ đã chốt
    with pytest.raises(dm.UserError):
        dm.submit_pref("nv3.demo", "san", "NV3", d, "XX")
    for k in range(25):                                                   # giới hạn mỗi người mỗi kỳ
        if len(dm.prefs("san", "NV3", draft)) >= dm.pref_limit("san"):
            break
        dm.submit_pref("nv3.demo", "san", "NV3", draft.day(k), "OFF")
    with pytest.raises(dm.UserError):
        dm.submit_pref("nv3.demo", "san", "NV3", draft.day(28), "OFF")
    rid = next(r for r in dm.prefs("san", "NV3", draft) if r["day_d"] == d)["id"]
    dm.withdraw_pref("nv3.demo", rid)
    assert all(r["day_d"] != d for r in dm.prefs("san", "NV3", draft))
    assert set(dm.pref_map(draft).values()) <= set(dm.pf.KINDS)
    st_rows = dm.pref_status(draft, dm.load_doc(draft.id))
    assert all("met" in r for r in st_rows)


def test_solver_honours_preferences():
    from app import service as svc
    from roster_core import preferences as pf
    doc = svc.sample_doc("binh_thuong")
    prefs = {("NV2", 4): pf.OFF, ("NV7", 9): pf.OFF, ("NV11", 14): pf.NO_N}
    out = svc.solve_doc(doc, 20, prefs=prefs)
    assert out.doc is not None and not [v for v in out.violations if v.severity == "LOI"]
    # quy tắc mềm, có giới hạn thời gian: máy bận thì có thể chưa tìm ra lời giải tốt nhất (chạy riêng: 3/3)
    assert pf.summary(prefs, out.doc.grid)[0] >= 2


def test_dept_rule_params_override_ruleset(db):
    base = {r["path"]: r for r in dm.rule_params("san")}
    assert base["coverage.N_per_day"]["value"] == 4 and not base["coverage.N_per_day"]["changed"]
    with pytest.raises(dm.Denied):
        dm.set_rule_params("nv3.demo", "san", {"coverage.N_per_day": 3})
    with pytest.raises(dm.UserError):
        dm.set_rule_params("ddt.demo", "san", {"coverage.N_per_day": 99})
    with pytest.raises(dm.UserError):
        dm.set_rule_params("ddt.demo", "san", {"hours_target.min_hours": 220, "hours_target.max_hours": 210})
    with pytest.raises(dm.UserError):
        dm.set_rule_params("ddt.demo", "san", {"hours_target.min_hours_per_week": 60,
                                                "hours_target.max_hours_per_week": 40})
    n = dm.set_rule_params("ddt.demo", "san", {"hours_target.min_hours_per_week": 36,
                                               "hours_target.max_hours_per_week": 60, "preferences.max_per_staff": 3})
    assert n == 3 and dm.dept_ruleset("san")["n_custom"] == 3
    rs = dm.dept_rules("san")
    assert rs["hours_target"]["min_hours_per_week"] == 36 and rs["coverage"]["N_per_day"] == 4
    doc = dm.load_doc(dm.periods("san")[0].id)
    assert dm.svc.rs(doc)["hours_target"]["max_hours_per_week"] == 60    # lịch của khoa dùng điều kiện mới
    assert dm.pref_limit("san") == 3
    assert dm.dept_rules("nhi")["hours_target"].get("min_hours_per_week") == 44          # khoa khác giữ mặc định
    dm.reset_rule_params("ddt.demo", "san")
    assert dm.dept_ruleset("san")["n_custom"] == 0


def test_weekly_hours_warning():
    """Giờ mỗi tuần: tắt bắt buộc thì dưới mức chỉ là cảnh báo W6; bật (mặc định 44h) thì là lỗi V12."""
    from app import service as svc
    soft = '{"hard_rules": {"min_week_hours_hard": false}, "hours_target": {"min_hours_per_week": 80}}'
    _, vs = svc.check(svc.open_roster("x.xlsx", svc.sample_bytes("lich_tu_xep"), overrides=soft))
    assert any(v.rule == "W6" for v in vs) and not any(v.rule == "V12" for v in vs)
    off = '{"hard_rules": {"min_week_hours_hard": false}, "hours_target": {"min_hours_per_week": 0}}'
    _, vs0 = svc.check(svc.open_roster("x.xlsx", svc.sample_bytes("lich_tu_xep"), overrides=off))
    assert not any(v.rule in ("W6", "V12") for v in vs0)
    _, vs1 = svc.check(svc.open_roster("x.xlsx", svc.sample_bytes("lich_tu_xep")))
    assert any(v.rule == "V12" and "44h" in v.message for v in vs1) and not any(v.rule == "W6" for v in vs1)


def test_job_title_units(db):
    d = dm.dept("san_bs")
    assert (d["khoa"], d["chuc_danh"], d["label"]) == ("Khoa Sản", "BS", "Khoa Sản · Bác sĩ")
    assert dm.dept("san")["chuc_danh"] == "DD" and dm.dept("duoc")["cd_label"] == "Dược sĩ"
    assert {u["chuc_danh"] for u in dm.units_of_khoa("Khoa Sản")} == {"BS", "DD"}
    pid = dm.create_next_period("bs.demo", "san_bs")
    doc = dm.load_doc(pid)
    assert "LeadBS1" in {r.code for r in doc.raw.rows} and dm.svc.rs(doc)["coverage"]["D_per_day"] == 2
    with pytest.raises(dm.Denied):
        dm.create_next_period("bs.demo", "san")                 # bác sĩ không xếp lịch điều dưỡng
    did = dm.add_dept("admin.demo", "Khoa Mắt (giả lập)", "bac_si_gia_lap", "BS")
    assert dm.dept(did)["label"] == "Khoa Mắt (giả lập) · Bác sĩ"
    with pytest.raises(dm.UserError):
        dm.add_dept("admin.demo", "Khoa Mắt (giả lập)", "bac_si_gia_lap", "BS")


def test_demo_khoa_have_nurse_and_doctor_schedules(db):
    """Mỗi khoa lâm sàng giả lập có lịch Điều dưỡng và Bác sĩ (Điều dưỡng trước); Khoa Dược chỉ có Dược sĩ."""
    khoa = {d["khoa"] for d in dm.depts()}
    assert {"Khoa Khám bệnh", "Khoa Dược", "Khoa Hồi sức tích cực", "Khoa Cấp cứu"} <= khoa
    assert not any("giả lập" in k for k in khoa)
    for k in khoa - {"Khoa Dược"}:
        assert [u["chuc_danh"] for u in dm.units_of_khoa(k)] == ["DD", "BS"], k
    assert [u["chuc_danh"] for u in dm.units_of_khoa("Khoa Dược")] == ["DS"]
    assert dm.dept_ruleset("khambenh")["unconfirmed"]                        # bộ mẫu, chưa khoa xác nhận
    # tài khoản demo "Xếp lịch" xếp được mọi lịch
    assert {a["dept"] for a in dm.assignments(dm.DEMO_SCHEDULER)} == {d["id"] for d in dm.depts()}
    assert all(a["role"] == dm.XEP for a in dm.assignments(dm.DEMO_SCHEDULER))


def test_old_demo_names_are_renamed(db):
    """Dữ liệu demo bản cũ: tên khoa có "(giả lập)" được bỏ; tên quản trị đã sửa thì giữ."""
    store.run("UPDATE dept SET name='Khoa Nhi (giả lập)' WHERE id='nhi'")
    store.run("UPDATE dept_group SET khoa='Khoa Nhi (giả lập)' WHERE dept IN ('nhi', 'nhi_bs')")
    store.run("UPDATE dept_group SET khoa='Khoa Ngoại A' WHERE dept IN ('ngoai', 'ngoai_bs')")
    dm._add_demo_depts()
    assert dm.dept("nhi")["name"] == "Khoa Nhi" and dm.dept("nhi_bs")["khoa"] == "Khoa Nhi"
    assert dm.dept("ngoai")["khoa"] == "Khoa Ngoại A"
