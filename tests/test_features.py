"""Kiểm thử các tính năng thêm để khoa dùng thử trên dữ liệu giả lập: phiên đăng nhập, đổi mật khẩu,
hai người sửa cùng kỳ, giao dịch, danh sách nhân sự, sổ giờ thừa và nghỉ bù, phép năm, ngày lễ,
ngày sự kiện, CN bị gọi vào trực, giờ tối thiểu bắt buộc, xuất CSV, sao lưu và khôi phục.

Ngày cố định 28/11/2026 (conftest): kỳ 12/2026 (26/11–25/12) và 1/2027 đã chốt, kỳ 2/2027 (26/01–25/02/2027) Nháp.
"""
from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, timedelta

import pytest

from app import domain as dm
from app import service as svc
from app import store
from roster_core.fairness import staff_stats
from roster_core.models import INPATIENT, Staff
from roster_core.validator import LOI, _tiers_fit, summary


def _draft() -> dm.Period:
    return next(p for p in dm.periods("san") if not p.locked)


def _locked() -> dm.Period:
    return dm.default_view_period("san")          # kỳ đã chốt chứa hôm nay


def _free_day(p: dm.Period, doc, staff: str, after: date) -> int:
    return next(i for i in range(p.n) if p.day(i) > after and doc.grid.get((staff, i)) is None)


# --- Tài khoản, phiên đăng nhập -------------------------------------------------------------

def test_sessions_and_change_password(db):
    tok, exp = dm.new_session("nv3.demo")
    tok2, _ = dm.new_session("nv3.demo")
    assert dm.session_info(tok)["username"] == "nv3.demo" and exp > datetime.now()
    assert dm.session_info("khong-co") is None and dm.session_info(None) is None
    with pytest.raises(dm.UserError):
        dm.change_password("nv3.demo", "sai", "MatKhauMoi123")
    with pytest.raises(dm.UserError):
        dm.change_password("nv3.demo", "demo", "ngan")                     # ít hơn 8 ký tự
    with pytest.raises(dm.UserError):
        dm.change_password("nv3.demo", "demo", "nv3.demo2026")             # chứa tên đăng nhập
    dm.change_password("nv3.demo", "demo", "MatKhauMoi123", keep_token=tok)
    assert dm.session_info(tok) is not None and dm.session_info(tok2) is None      # nơi khác bị đăng xuất
    assert dm.login("nv3.demo", "demo")[0] is None and dm.login("nv3.demo", "MatKhauMoi123")[0] is not None
    dm.end_session(tok)
    assert dm.session_info(tok) is None
    t3, _ = dm.new_session("nv3.demo")
    dm.reset_password("admin.demo", "nv3.demo")
    assert dm.session_info(t3) is None                                     # quản trị đặt lại: đăng xuất mọi nơi
    t4, _ = dm.new_session("nv6.demo")
    dm.set_active("admin.demo", "nv6.demo", False)
    assert dm.session_info(t4) is None


def test_lockout_ends_after_15_minutes(db):
    for _ in range(dm.MAX_FAILS):
        _, err = dm.login("nv9.demo", "sai")
    assert f"{dm.LOCK_MINUTES} phút" in err
    assert "Thử lại sau" in dm.login("nv9.demo", "demo")[1]
    old = (datetime.now() - timedelta(minutes=dm.LOCK_MINUTES + 1)).isoformat(timespec="seconds")
    store.run("UPDATE account SET locked_at=? WHERE username='nv9.demo'", old)
    acc, err = dm.login("nv9.demo", "demo")
    assert acc is not None and err is None


# --- Hai người sửa cùng kỳ, giao dịch ---------------------------------------------------------

def test_second_save_of_same_draft_is_refused(db):
    p = _draft()
    a, b = dm.load_doc(p.id), dm.load_doc(p.id)                # ddt.demo và tk.demo cùng mở kỳ Nháp
    dm.save_draft("ddt.demo", p.id, dm.apply_changes(a, [("NV1", 2, None, "P")]), "thử", base_version=a.version)
    with pytest.raises(dm.Conflict) as e:
        dm.save_draft("tk.demo", p.id, dm.apply_changes(b, [("NV2", 2, None, "P")]), "thử", base_version=b.version)
    assert "Điều dưỡng trưởng" in str(e.value)
    cur = dm.load_doc(p.id)
    assert cur.grid[("NV1", 2)] == "P" and cur.grid.get(("NV2", 2)) is None      # không ghi đè người lưu trước
    assert dm.period(p.id).saved_by == dm.display("ddt.demo")
    with pytest.raises(dm.Conflict):
        dm.lock("ddt.demo", p.id, confirm_errors=True, base_version=b.version)
    dm.lock("ddt.demo", p.id, confirm_errors=True, base_version=cur.version)
    with pytest.raises(dm.UserError):
        dm.lock("tk.demo", p.id, confirm_errors=True)                           # đã chốt rồi


def test_after_lock_change_on_old_version_is_refused(db):
    p = _locked()
    doc = dm.load_doc(p.id)
    later = dm.today() + timedelta(days=2)
    i, j = _free_day(p, doc, "NV1", later), _free_day(p, doc, "NV2", later)
    dm.apply_after_lock("ddt.demo", p.id, [("NV1", i, None, "P")], "thử", confirm=True, base_version=doc.version)
    with pytest.raises(dm.Conflict):
        dm.apply_after_lock("tk.demo", p.id, [("NV2", j, None, "P")], "thử", confirm=True, base_version=doc.version)
    assert dm.load_doc(p.id).grid.get(("NV2", j)) is None


def test_failed_change_writes_nothing(db, monkeypatch):
    p = _locked()
    doc = dm.load_doc(p.id)
    i = _free_day(p, doc, "NV1", dm.today() + timedelta(days=2))

    def boom(*_a, **_k):
        raise RuntimeError("mất điện giữa chừng")

    monkeypatch.setattr(dm, "notify", boom)
    with pytest.raises(RuntimeError):
        dm.apply_after_lock("ddt.demo", p.id, [("NV1", i, None, "P")], "thử hỏng", confirm=True)
    after = dm.load_doc(p.id)
    assert after.grid.get(("NV1", i)) is None and after.version == doc.version
    assert not [r for r in dm.edit_log(p.id) if r["reason"] == "thử hỏng"]


# --- Danh sách nhân sự ----------------------------------------------------------------------

def test_staff_list_add_move_remove(db):
    p = _draft()
    before = dm.load_doc(p.id)
    assert dm.suggest_code(p.id, "member") == "NV13" and dm.suggest_code(p.id, "lead") == "LeadDD5"
    for kind, code, after in (("member", "XYZ1", "NV12"),      # mã không phải nội trú theo bộ quy tắc
                              ("member", "NV13", None),        # thành viên đứng trước mọi Lead
                              ("member", "NV12", "NV12")):     # trùng mã
        with pytest.raises(dm.UserError):
            dm.add_staff("ddt.demo", p.id, kind, code, "Hs", after=after)
    with pytest.raises(dm.Denied):
        dm.add_staff("nv3.demo", p.id, "member", "NV13", "Hs", after="NV12")
    dm.add_staff("ddt.demo", p.id, "member", "NV13", "", after="NV12")
    rows = {r["code"]: r for r in dm.staff_rows(p.id)}
    assert (rows["NV13"]["tua"], rows["NV13"]["coc"], rows["NV13"]["title"]) == (4, 5, rows["NV12"]["title"])
    assert rows["NV13"]["block"] == rows["NV12"]["block"]
    doc = dm.load_doc(p.id)
    assert all(doc.grid.get(k) == v for k, v in before.grid.items())          # lịch của người khác giữ nguyên
    assert doc.raw.history["NV1"] == before.raw.history["NV1"]               # giữ 2 ngày cuối tháng trước
    dm.move_staff("ddt.demo", p.id, "NV13", -1)
    order = [r["code"] for r in dm.staff_rows(p.id)]
    assert order.index("NV13") == order.index("NV12") - 1
    with pytest.raises(dm.UserError):
        dm.move_staff("ddt.demo", p.id, "HCT1", -1)                           # đã ở đầu khối
    with pytest.raises(dm.UserError):
        dm.set_staff_title("ddt.demo", p.id, "NV13", "=HYPERLINK(\"x\")")       # chặn công thức trong Excel
    dm.set_staff_title("ddt.demo", p.id, "NV13", "ĐD")
    assert {r["code"]: r["title"] for r in dm.staff_rows(p.id)}["NV13"] == "ĐD"
    assert any("tài khoản" in w for w in dm.remove_warnings(p.id, "NV3"))
    dm.remove_staff("ddt.demo", p.id, "NV13")
    assert "NV13" not in {r["code"] for r in dm.staff_rows(p.id)}
    assert any("NV13" in r["reason"] for r in dm.edit_log(p.id))
    with pytest.raises(dm.UserError):
        dm.add_staff("ddt.demo", _locked().id, "member", "NV13", "Hs", after="NV12")    # kỳ đã chốt
    dm.add_staff("ddt.demo", p.id, "member", "NV13", "Hs", after="NV12")
    nxt = dm.create_next_period("ddt.demo", "san")                          # kỳ sau nối tiếp danh sách mới
    assert "NV13" in {r.code for r in dm.load_doc(nxt).raw.rows}
    out = svc.solve_doc(dm.load_doc(p.id), 8)                               # tua 5 người vẫn xếp được
    assert out.doc is not None and not [v for v in out.violations if v.severity == LOI]


# --- Sổ giờ thừa, nghỉ bù ----------------------------------------------------------------------

def test_nb_day_reduces_overtime_balance(db):
    p = dm.locked_periods("san")[0]
    doc = dm.load_doc(p.id)
    i = next(i for i in range(p.n) if doc.grid.get(("NV5", i)) is None)

    def first_row(code: str) -> dm.LedgerRow:
        dm._write_doc(p.id, replace(doc, grid={**doc.grid, ("NV5", i): code}))
        return dm.overtime("san")[1]["NV5"][0]

    rp, rnb = first_row("P"), first_row("NB")
    assert rp.hours == rnb.hours and (rp.nb, rnb.nb) == (0, 8)
    assert rnb.end == rp.end - 8                     # nghỉ bù trừ vào số dư, nghỉ phép thì không
    assert rnb.delta == rnb.hours - rnb.nb - rnb.quota


def test_ledger_opening_adjustment_and_overdue(db):
    st = {"neg": 0, "buckets": [[2026, 20]]}
    dm._fifo(st, -5, 2027)
    assert st == {"neg": 0, "buckets": [[2026, 15]]}
    assert dm._overdue(st, 2027, 3, 3) == (None, 0) and dm._overdue(st, 2027, 4, 3) == (2026, 15)
    dm._fifo(st, -30, 2027)
    assert st == {"neg": 15, "buckets": []}
    dm._fifo(st, 20, 2027)
    assert st == {"neg": 0, "buckets": [[2027, 5]]}

    p1 = dm.locked_periods("san")[0]
    base = dm.overtime("san")[1]["NV3"]
    dm.set_opening("ddt.demo", "san", "NV3", 20, "Sổ ghi nợ cũ")
    with pytest.raises(dm.Denied):
        dm.set_opening("nv3.demo", "san", "NV3", 50)
    with pytest.raises(dm.UserError):
        dm.add_adjustment("ddt.demo", p1.id, "NV3", -8, "  ")              # bắt buộc ghi lý do
    with pytest.raises(dm.UserError):
        dm.add_adjustment("ddt.demo", _draft().id, "NV3", -8, "Quy ra tiền")   # chỉ kỳ đã chốt
    aid = dm.add_adjustment("ddt.demo", p1.id, "NV3", -8, "Quy ra tiền")
    rows = dm.overtime("san")[1]["NV3"]
    assert rows[0].start == base[0].start + 20 and rows[0].adjust == -8 and rows[0].end == base[0].end + 12
    assert rows[1].start == rows[0].end
    dm.remove_adjustment("ddt.demo", aid)
    assert dm.overtime("san")[1]["NV3"][0].end == base[0].end + 20
    sheet = dm.ledger_sheet(_draft().id)
    row = next(x for x in sheet["rows"] if x["staff"] == "NV3")
    assert row["start"] == dm.overtime("san")[1]["NV3"][-1].end and "dự kiến" in row["note"]


def test_payback_targets_only_when_enabled(db):
    p = _draft()
    dm.set_opening("ddt.demo", "san", "NV3", 400)          # số dư lớn, không phụ thuộc lịch giả lập đã xếp
    assert dm.payback_targets(p) == {}
    dm.set_rule_params("ddt.demo", "san", {"ot_ledger.solver_uses_balance": True})
    targets = dm.payback_targets(p)
    problem, _ = svc.check(dm.load_doc(p.id))
    lo, _ = problem.hours_range()
    bal = dm.balances_before("san", p.start)
    assert bal["NV3"] > 16 and "NV3" in targets and lo <= targets["NV3"] < problem.monthly_quota()
    assert all(bal[s] > 0 for s in targets)                # chỉ người còn giờ thừa


# --- Phép năm -----------------------------------------------------------------------------------

def test_annual_leave_balance(db):
    bal = dm.leave_balance("san", "NV3", 2026)
    assert bal["total"] == 12 and bal["used"] >= 1 and bal["left"] == 12 - bal["used"]   # ngày P đã duyệt
    dm.set_start_year("ddt.demo", "san", "NV3", 2016)
    assert dm.annual_entitlement("san", "NV3", 2026)[0] == 14             # 10 năm: cứ đủ 5 năm thêm 1 ngày
    dm.set_rule_params("ddt.demo", "san", {"leave_policy.seniority_repeat": False})
    assert dm.annual_entitlement("san", "NV3", 2026)[0] == 13             # chỉ cộng một lần
    with pytest.raises(dm.UserError):
        dm.set_start_year("ddt.demo", "san", "NV3", 2099)
    p = _draft()                                                          # ô P điền tay trên lịch cũng tính
    doc = dm.load_doc(p.id)
    dm.save_draft("ddt.demo", p.id, dm.apply_changes(doc, [("NV3", 3, None, "P")]))
    assert dm.leave_balance("san", "NV3", 2027)["used"] == 1


# --- Ngày lễ, ngày sự kiện ---------------------------------------------------------------------

def test_dept_holiday_changes_quota_and_is_painted(db):
    p = _draft()
    d = p.day(8)                                                          # Thứ 4, 03/02/2027
    q0 = svc.check(dm.load_doc(p.id))[0].monthly_quota()
    with pytest.raises(dm.Denied):
        dm.add_holiday("nv3.demo", "san", d)
    dm.add_holiday("ddt.demo", "san", d, "Ngày lễ thử")
    doc = dm.load_doc(p.id)
    problem, _ = svc.check(doc)
    assert problem.is_holiday(8) and problem.monthly_quota() == q0 - 8
    back = svc.open_roster("ra.xlsx", dm.export_period(p.id, doc, []))
    assert d in back.raw.holidays                                         # file tải về tô cột ngày lễ
    later = date(2027, 3, 3)
    dm.add_holiday("ddt.demo", "san", later)
    nxt = dm.load_doc(dm.create_next_period("ddt.demo", "san"))
    assert later in nxt.raw.holidays                                      # kỳ tạo sau tô sẵn cột ngày lễ
    dm.remove_holiday("ddt.demo", "san", d)
    assert not svc.check(dm.load_doc(p.id))[0].is_holiday(8)


def test_event_day_needs_more_people(db):
    p = _draft()
    i = 7                                                                 # Thứ 3, 02/02/2027
    with pytest.raises(dm.UserError):
        dm.set_event_day("ddt.demo", "san", p.day(i), 3, 4)              # ít hơn ngày thường
    with pytest.raises(dm.UserError):
        dm.set_event_day("ddt.demo", "san", p.day(i), 4, 4)              # bằng ngày thường
    dm.set_event_day("ddt.demo", "san", p.day(i), 5, 5, "Khách phòng tổng thống")
    doc = dm.load_doc(p.id)
    problem, _ = svc.check(doc)
    assert (problem.need("D", i), problem.need("N", i), problem.need("D", i + 1)) == (5, 5, 4)
    out = svc.solve_doc(doc, 10)
    assert out.doc is not None and not [v for v in out.violations if v.severity == LOI]
    pool = [s.code for s in problem.staff if s.kind in ("noi_tru", "du_phong")]
    assert [sum(out.doc.grid.get((c, i)) == x for c in pool) for x in ("D", "N")] == [5, 5]

    p1 = _locked()                                                        # kỳ đã chốt: thêm người giữa tháng
    doc1 = dm.load_doc(p1.id)
    j = next(k for k in range(p1.n) if p1.day(k) > dm.today() + timedelta(days=3)
             and sum(doc1.grid.get((c, k)) == "D" for c in pool) == 4)
    dm.set_event_day("ddt.demo", "san", p1.day(j), 5, 4)
    doc1 = dm.load_doc(p1.id)
    assert (j, "D", 4, 5) in dm.event_gaps(p1, doc1)
    assert any(v.rule == "V1" and v.day == j for v in dm.errors(doc1))
    c = dm.candidates(doc1, j, "D")
    assert c and not c[0].new_errors
    dm.apply_after_lock("ddt.demo", p1.id, [c[0].change], "Bổ sung người ngày sự kiện", base_version=doc1.version)
    after = dm.load_doc(p1.id)
    assert not dm.event_gaps(p1, after) and not any(v.rule in ("V1", "V10") and v.day == j for v in dm.errors(after))


def test_tiers_fit_with_extra_people():
    def s(code: str, tier: int) -> Staff:
        lead = code.startswith("Lead")
        return Staff(code, "", 0, "noi_tru", lead, lead, 1, "", tier)

    lead_re, subs, reserve = r"^LeadDD\d+$", {"NV10"}, {3, 4}
    tua = [s("LeadDD1", 1), s("NV1", 2), s("NV2", 3), s("NV3", 4)]
    assert _tiers_fit(tua + [s("NV6", 4)], 4, lead_re, subs, reserve)       # người bổ sung cùng cọc 4
    assert _tiers_fit(tua + [s("LeadDD2", 1)], 4, lead_re, subs, reserve)   # thêm một Lead
    # thiếu cọc 2 mà người cọc 3 lên thay thì chỗ cọc 3 không còn người cọc 3 (thay dây chuyền)
    assert not _tiers_fit([s("LeadDD1", 1), s("NV2", 3), s("NV3", 4), s("NV6", 4), s("NV9", 4)], 4, lead_re, subs,
                          reserve)


# --- CN bị gọi vào trực --------------------------------------------------------------------------

def test_call_in_counts_as_cn_not_as_n(db):
    p = _locked()
    doc = dm.load_doc(p.id)
    i, who = dm.call_in_options(p, doc)[-1]
    before = {(v.rule, v.day) for v in dm.errors(doc)}
    dm.record_call_in("ddt.demo", p.id, who, i, "Đông khách", confirm=True, base_version=doc.version)
    doc2 = dm.load_doc(p.id)
    assert doc2.grid[(who, i)] == "N" and (who, i) in doc2.called_in and doc2.fills[(who, i)] == "00B0F0"
    new = {(r, d) for r, d in {(v.rule, v.day) for v in dm.errors(doc2)} - before if d == i}
    assert not new & {("V1", i), ("V6", i), ("V10", i)}                    # vẫn đủ người CN, tua N không bị thừa
    problem, _ = svc.check(doc2)
    assert next(x for x in staff_stats(problem, doc2.grid) if x.code == who).cn_called == 1
    assert dm.call_in_counts("san").get(who) == 1
    assert any("được gọi vào" in n["text"] for n in dm.notices("san", who))
    with pytest.raises(dm.UserError):
        dm.record_call_in("ddt.demo", p.id, who, p.n - 1)                 # ngày chưa tới
    back = svc.open_roster("ra.xlsx", dm.export_period(p.id, doc2, dm.errors(doc2)))
    assert (who, i) in back.called_in                                     # Excel: ô N tô xanh, đọc lại vẫn nhận ra
    dm.undo_call_in("ddt.demo", p.id, who, i)
    doc3 = dm.load_doc(p.id)
    assert doc3.grid[(who, i)] == "CN" and not doc3.called_in and (who, i) not in doc3.fills


# --- Giờ tối thiểu bắt buộc (K5) ------------------------------------------------------------------

def test_min_hours_hard_rule():
    ov = '{"hard_rules": {"min_hours_hard": true}}'
    doc = svc.open_roster("x.xlsx", svc.sample_bytes("lich_tu_xep"), overrides=ov)
    _, vs = svc.check(doc)
    assert any(v.rule == "V11" for v in vs) and not any(v.rule == "W1" for v in vs)
    assert summary(vs, svc.rs(doc).data)[1] == 12                          # 10 + V11 + V12 (44h/tuần)
    plain = svc.open_roster("x.xlsx", svc.sample_bytes("lich_tu_xep"))
    _, vs0 = svc.check(plain)
    assert not any(v.rule == "V11" for v in vs0) and summary(vs0, svc.rs(plain).data)[1] == 11
    base = svc.open_roster("x.xlsx", svc.sample_bytes("binh_thuong"), overrides=ov)
    row = {r.code: k for k, r in enumerate(base.raw.rows)}["NV3"]
    out = svc.solve_doc(svc.with_edits(base, {"cells": {f"{row}|{d}": ["M", 1] for d in range(14)}}), 5)
    assert out.doc is None and any("NV3" in m and "tối thiểu" in m for m in out.result.explanations)


# --- Giờ tối thiểu mỗi tuần bắt buộc (44h, V12) -----------------------------------------------------

def test_min_week_hours_hard_rule():
    base = svc.open_roster("x.xlsx", svc.sample_bytes("binh_thuong"))
    problem, _ = svc.check(base)
    assert problem.min_week_hours_hard() and problem.week_hours_range()[0] == 44 and problem.full_weeks()
    out = svc.solve_doc(base, 10)
    assert out.doc is not None and not any(v.rule == "V12" for v in out.violations)
    assert summary(out.violations, svc.rs(out.doc).data)[:2] == (11, 11)   # đạt 11/11, có V12
    # Máy xếp: mọi người nội trú đạt >= 44h trong từng tuần trọn T2–CN
    p2, _ = svc.check(out.doc)
    for s in (x for x in p2.staff if x.kind == INPATIENT):
        for days in p2.full_weeks():
            assert sum(p2.ruleset.hours_of(out.doc.grid.get((s.code, d))) for d in days) >= 44, (s.code, days[0])
    # Nghỉ không tính giờ (M) cả một tuần trọn: không xếp được, lý do chỉ đúng người và tuần
    wk = p2.full_weeks()[0]
    row = {r.code: k for k, r in enumerate(base.raw.rows)}["NV3"]
    out2 = svc.solve_doc(svc.with_edits(base, {"cells": {f"{row}|{d}": ["M", 1] for d in wk}}), 5)
    assert out2.doc is None
    assert any("NV3 tuần" in m and "44 giờ" in m for m in out2.result.explanations)
    # Khoa tắt bắt buộc: lịch đó chỉ còn cảnh báo W6
    soft = svc.open_roster("x.xlsx", svc.sample_bytes("binh_thuong"),
                           overrides='{"hard_rules": {"min_week_hours_hard": false}}')
    out3 = svc.solve_doc(svc.with_edits(soft, {"cells": {f"{row}|{d}": ["M", 1] for d in wk}}), 5)
    assert out3.doc is not None and not any(v.rule == "V12" for v in out3.violations)


# --- Xuất CSV, sao lưu -------------------------------------------------------------------------------

def test_csv_export(db):
    p = _locked()
    lines = dm.export_period_csv(p.id).decode("utf-8-sig").strip().splitlines()
    doc = dm.load_doc(p.id)
    assert lines[0].startswith("don_vi,ky,ma_nv") and len(lines) == 1 + len(doc.raw.rows) * p.n
    assert any(",NV3," in x and ",P,8," in x for x in lines)


def test_restore_and_reset_demo(db):
    data = dm.backup_db("admin.demo")
    with pytest.raises(dm.Denied):
        dm.backup_db("ddt.demo")
    dm.add_holiday("ddt.demo", "san", date(2027, 2, 3))
    with pytest.raises(dm.UserError):
        dm.restore_db("admin.demo", b"khong phai file sao luu")
    dm.restore_db("admin.demo", data)
    assert not dm.dept_holidays("san")
    backups = dm.auto_backups("admin.demo")
    assert backups and dm.auto_backup_bytes("admin.demo", backups[0]["name"]).startswith(store.SQLITE_MAGIC)
    dm.add_holiday("ddt.demo", "san", date(2027, 2, 3))
    dm.reset_demo("admin.demo")
    assert not dm.dept_holidays("san") and [p.status for p in dm.periods("san")] == ["draft", "locked", "locked"]
