"""Mục tiêu tối ưu (quy tắc 'nên có'), cộng dồn thành một hàm phạt cần nhỏ nhất.

Trọng số lấy từ ruleset['weights'], không hardcode.
Nhịp D-N-nghỉ của file mẫu không còn là mục tiêu (khoa xác nhận 20/11/2026): chỉ dùng làm
điểm xuất phát cho máy khi lịch còn trống (add_rotation_hint).
"""
from __future__ import annotations

from ortools.sat.python import cp_model

from . import preferences as pf
from .constraints import ModelBundle
from .models import INPATIENT, RESERVE


def _abs_dev(m: cp_model.CpModel, expr, target: int, ub: int, name: str):
    dev = m.NewIntVar(0, ub, name)
    m.Add(dev >= expr - target)
    m.Add(dev >= target - expr)
    return dev


def ad_count_expr(bundle: ModelBundle, d: int):
    """Số người làm AD trong ngày (mã trong ad_target.count_codes), cả khối hành chính lẫn nội trú."""
    p = bundle.problem
    codes = set(p.ruleset["ad_target"]["count_codes"])
    const = sum(1 for (s, dd), v in p.prefilled.items()
                if dd == d and v in codes and (s, d, v) not in bundle.x)
    return const + sum(bundle.x[s, d, "AD"] for s in bundle.schedulable if (s, d, "AD") in bundle.x)


def ad_target_for(problem, d: int) -> int:
    t = problem.ruleset["ad_target"]
    if problem.is_sunday(d) or problem.is_holiday(d):
        return int(t["sunday"])
    if problem.is_saturday(d):
        return int(t["saturday"])
    return int(t["weekday"])


def staff_hours_expr(bundle: ModelBundle, s: str, days: list[int] | None = None):
    p = bundle.problem
    rs = p.ruleset
    expr = 0
    for d in (range(p.n_days) if days is None else days):
        pre = p.prefilled.get((s, d))
        if pre is not None and (s, d, pre) not in bundle.x:
            expr += rs.hours_of(pre)
        for c in ("D", "N", "AD", "CN"):
            if (s, d, c) in bundle.x:
                expr += rs.hours_of(c) * bundle.x[s, d, c]
    return expr


def _spread(m: cp_model.CpModel, vals: list, ub: int, name: str):
    hi = m.NewIntVar(0, ub, f"{name}_max")
    lo = m.NewIntVar(0, ub, f"{name}_min")
    m.AddMaxEquality(hi, vals)
    m.AddMinEquality(lo, vals)
    return hi - lo


def add_objective(bundle: ModelBundle) -> None:
    p = bundle.problem
    m = bundle.model
    w = p.ruleset["weights"]
    x = bundle.x
    terms = []
    inpatient = [s for s in p.staff if s.kind == INPATIENT]
    reserve = [s for s in p.staff if s.kind == RESERVE]
    leave = p.ruleset.leave_codes
    n = p.n_days

    def on_leave(s: str, d: int) -> bool:
        return p.prefilled.get((s, d)) in leave

    # 1. Hạn chế gọi người dự phòng (OUT4-5)
    for s in reserve:
        for d in range(n):
            terms.append(w["reserve_shift"] * (x[s.code, d, "D"] + x[s.code, d, "N"]))

    # 2. Số người làm AD mỗi ngày gần mục tiêu (ngày thường khoảng 12).
    #    Chủ nhật, ngày lễ: tối thiểu 1 người là quy tắc bắt buộc; thêm người chỉ khi có người thiếu giờ,
    #    nên mỗi người thêm bị phạt vừa đủ để máy chỉ thêm cho người dưới mức giờ tối thiểu.
    for d in range(n):
        if p.is_sunday(d) or p.is_holiday(d):
            extra = m.NewIntVar(0, len(inpatient), f"adextra_{d}")
            m.Add(extra >= sum(x[s.code, d, "AD"] for s in inpatient) - ad_target_for(p, d))
            terms.append(w["sunday_extra_ad"] * extra)
            continue
        dev = _abs_dev(m, ad_count_expr(bundle, d), ad_target_for(p, d), 60, f"addev_{d}")
        terms.append(w["ad_target_deviation"] * dev)

    # 3. CN ưu tiên người vừa trực N đêm trước
    for s in inpatient:
        c = s.code
        for d in range(1, n):
            cn_bad = m.NewBoolVar(f"cnbad_{c}_{d}")
            m.Add(cn_bad >= x[c, d, "CN"] - x[c, d - 1, "N"])
            terms.append(w["cn_not_after_night"] * cn_bad)
        if c in p.history and n and p.before(c, 1) != "N":
            terms.append(w["cn_not_after_night"] * x[c, 0, "CN"])

    # 4. Cả nhóm (tua) đi cùng Lead của nhóm
    leads = {s.group: s.code for s in inpatient if s.is_lead}
    for s in inpatient:
        lead = leads.get(s.group)
        if lead is None or lead == s.code:
            continue
        for d in range(n):
            if on_leave(s.code, d) or on_leave(lead, d):
                continue
            for shift in ("D", "N"):
                mis = m.NewBoolVar(f"grp_{s.code}_{d}_{shift}")
                m.Add(mis >= x[s.code, d, shift] - x[lead, d, shift])
                m.Add(mis >= x[lead, d, shift] - x[s.code, d, shift])
                terms.append(w["group_mismatch"] * mis)

    # 5. Thay người: ưu tiên người cùng cọc (người cọc liền kề chỉ khi không xếp được)
    if bundle.tier_moves:
        terms.append(w["tier_substitute"] * sum(bundle.tier_moves))

    # 6. Tổng giờ gần định mức tháng, phạt thêm khi ra ngoài khoảng cho phép (200–216h)
    quota = p.monthly_quota()
    lo, hi = p.hours_range()
    for s in inpatient:
        hours = staff_hours_expr(bundle, s.code)
        dev = _abs_dev(m, hours, quota, 400, f"hdev_{s.code}")
        out = m.NewIntVar(0, 400, f"hout_{s.code}")
        m.Add(out >= lo - hours)
        m.Add(out >= hours - hi)
        terms.append(dev)                                   # càng gần định mức càng tốt
        terms.append(w["hours_deviation_per_hour"] * out)   # phạt nặng khi ra ngoài khoảng cho phép

    # 6b. Giờ mỗi tuần trọn vẹn (Thứ 2 – Chủ nhật) trong khoảng khoa đặt, nếu có (điều kiện khoa tự chỉnh)
    wk = p.week_hours_range()
    if wk:
        wlo, whi = wk
        ww = int(w.get("weekly_hours_out", 5))
        for s in inpatient:
            for k, days in enumerate(p.full_weeks()):
                h = staff_hours_expr(bundle, s.code, days)
                out = m.NewIntVar(0, 400, f"wout_{s.code}_{k}")
                m.Add(out >= wlo - h)
                m.Add(out >= h - whi)
                terms.append(ww * out)

    # 7. Chia đều ca đêm, ngày Chủ nhật đi làm và ca CN (call N)
    if inpatient:
        nights = [sum(x[s.code, d, "N"] for d in range(n)) for s in inpatient]
        suns = [sum(bundle.work(s.code, d) for d in range(n) if p.is_sunday(d)) for s in inpatient]
        cns = [sum(x[s.code, d, "CN"] for d in range(n)) for s in inpatient]
        for name, vals, weight in (("night", nights, w["night_spread"]), ("sun", suns, w["sunday_spread"]),
                                   ("cn", cns, w["cn_spread"])):
            terms.append(weight * _spread(m, vals, n, name))

    # 8. Nguyện vọng ca của nhân viên (muốn nghỉ, muốn D/N, không muốn đêm): phạt mỗi nguyện vọng không đáp ứng
    wp = pf.weight(p.ruleset)
    for (s, d), kind in p.preferences.items():
        if not 0 <= d < n or (s, d, "D") not in x:
            continue                                        # người không do máy xếp, hoặc ngày ngoài kỳ
        if kind == pf.OFF:
            terms.append(wp * bundle.work(s, d, pf.WORK))
        elif kind == pf.WANT_D:
            terms.append(wp * (1 - x[s, d, "D"]))
        elif kind == pf.WANT_N:
            terms.append(wp * (1 - x[s, d, "N"]))
        elif kind == pf.NO_N:
            terms.append(wp * x[s, d, "N"])

    m.Minimize(sum(terms))
    add_rotation_hint(bundle)


def _phase_from_history(p, code: str) -> int | None:
    """Pha của nhịp D(0)-N(1)-nghỉ(2)-nghỉ(3) tại ngày đầu kỳ, suy từ 2 ngày cuối tháng trước."""
    if code not in p.history:
        return None
    h1, h2 = p.before(code, 1), p.before(code, 2)
    if h1 == "D":
        return 1
    if h1 == "N":
        return 2
    if h2 == "N":
        return 3
    if h1 in (None, "CN") and h2 in (None, "CN"):
        return 0
    return None


def add_rotation_hint(bundle: ModelBundle) -> None:
    """Gợi ý điểm xuất phát cho solver: nhịp D-N-nghỉ-nghỉ theo nhóm, các nhóm lệch nhau 1 ngày
    (như file mẫu). Nếu biết lịch tháng trước thì nối tiếp pha của từng nhóm.
    Chỉ là gợi ý để máy bắt đầu nhanh khi lịch còn trống, không phải quy tắc."""
    p = bundle.problem
    members: dict[int, list[str]] = {}
    for s in p.staff:
        if s.kind == INPATIENT and s.group:
            members.setdefault(s.group, []).append(s.code)
    groups = sorted(members)
    start: dict[int, int] = {}
    for g in groups:
        votes = [ph for c in members[g] if (ph := _phase_from_history(p, c)) is not None]
        start[g] = max(set(votes), key=votes.count) if votes else (-groups.index(g)) % 4
    for s in p.staff:
        if s.kind != INPATIENT or not s.group:
            continue
        for d in range(p.n_days):
            phase = (start[s.group] + d) % 4
            for c in ("D", "N", "AD", "CN"):
                want = (phase == 0 and c == "D") or (phase == 1 and c == "N")
                bundle.model.AddHint(bundle.x[s.code, d, c], 1 if want else 0)
