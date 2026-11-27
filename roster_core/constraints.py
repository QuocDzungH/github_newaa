"""Quy tắc bắt buộc dưới dạng ràng buộc CP-SAT.

Chỉ solver (optimizer.py, explain.py) dùng file này. validator.py kiểm tra lại
kết quả bằng code riêng và không được import file này.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ortools.sat.python import cp_model

from .models import FIXED, INPATIENT, RESERVE, WORK_CODES, Problem, Staff


@dataclass
class ModelBundle:
    model: cp_model.CpModel
    problem: Problem
    x: dict[tuple[str, int, str], cp_model.IntVar]      # (mã NV, ngày, mã ca) -> 0/1
    schedulable: list[str]                               # nội trú + dự phòng
    slack: dict[tuple[str, int], cp_model.IntVar] = field(default_factory=dict)
    # Biến "ngồi chỗ của cọc khác" (thay người khác cọc), để mục tiêu phạt nhẹ
    tier_moves: list[cp_model.IntVar] = field(default_factory=list)

    def work(self, s: str, d: int, codes=("D", "N", "AD")):
        return sum(self.x[s, d, c] for c in codes if (s, d, c) in self.x)


# Ca ban ngày: sau ca N, hôm sau không được làm các ca này
DAY_CODES = ("D", "AD")


def staff_hours_expr(bundle: ModelBundle, s: str, days: list[int] | None = None):
    """Tổng giờ của người `s` (ô có sẵn tính theo mã, ô máy xếp theo biến), trên cả kỳ hoặc các ngày `days`."""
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


def allowed_codes(kind: str) -> tuple[str, ...]:
    # Người dự phòng (OUT4-5) chỉ vào vị trí NV trong tua D/N
    return ("D", "N") if kind == RESERVE else WORK_CODES


def tier_rule_on(problem: Problem) -> bool:
    return bool(problem.ruleset["hard_rules"].get("tier_substitution")) and "tiers" in problem.ruleset.data


def seats_for(s: Staff, n_seats: int, reserve_seats: list[int]) -> list[int]:
    """Các chỗ (cọc 1..n) người này được ngồi trong một tua D/N.

    Chỗ cọc 1 (đứng đầu tua): chỉ Lead hoặc người thay Lead (NV10). Các chỗ khác: cùng cọc hoặc
    lệch 1 cọc. Người dự phòng: các chỗ ghi trong ruleset (cọc 3, 4).
    """
    if s.kind == RESERVE:
        return [k for k in reserve_seats if 1 <= k <= n_seats]
    out = []
    for k in range(1, n_seats + 1):
        if k == 1:
            ok = s.tier == 1 or s.can_lead
        else:
            ok = s.tier is None or abs(s.tier - k) <= 1
        if ok:
            out.append(k)
    return out


def build_model(problem: Problem, with_slack: bool = False) -> ModelBundle:
    """Dựng mô hình. with_slack=True cho phép thiếu người (có phạt) để chẩn đoán vô nghiệm."""
    rs = problem.ruleset
    cov = rs["coverage"]
    hard = rs["hard_rules"]
    m = cp_model.CpModel()
    sched = [s for s in problem.staff if s.kind in (INPATIENT, RESERVE)]
    x: dict[tuple[str, int, str], cp_model.IntVar] = {}

    for s in sched:
        for d in range(problem.n_days):
            for c in allowed_codes(s.kind):
                x[s.code, d, c] = m.NewBoolVar(f"x_{s.code}_{d}_{c}")
            cell = [x[s.code, d, c] for c in allowed_codes(s.kind)]
            m.AddAtMostOne(cell)                                   # một ô một mã ca

            pre = problem.prefilled.get((s.code, d))
            if pre is not None and hard["keep_prefilled_cells"]:
                for c in allowed_codes(s.kind):                    # giữ nguyên ô đã điền
                    m.Add(x[s.code, d, c] == (1 if c == pre else 0))
            elif (s.code, d) in problem.blocked:
                for c in allowed_codes(s.kind):                    # ô người dùng đã xóa: để trống
                    m.Add(x[s.code, d, c] == 0)

    bundle = ModelBundle(model=m, problem=problem, x=x, schedulable=[s.code for s in sched])
    leads = {s.code for s in sched if s.can_lead}
    inpatient = [s.code for s in sched if s.kind == INPATIENT]
    tiers = tier_rule_on(problem)

    # Chủ nhật, ngày lễ: tối thiểu k người nội trú làm AD (thêm người khi có người thiếu giờ: xem objective)
    k_ad = int(hard.get("inpatient_AD_on_sunday_holiday", 0) or 0)
    if k_ad:
        for d in range(problem.n_days):
            if problem.is_sunday(d) or problem.is_holiday(d):
                ad = sum(x[s, d, "AD"] for s in inpatient)
                if with_slack:
                    short = m.NewIntVar(0, k_ad, f"sunad_{d}")
                    bundle.slack["sun_ad", d] = short
                    m.Add(ad + short >= k_ad)
                else:
                    m.Add(ad >= k_ad)

    calls = problem.called_in          # người CN bị gọi vào làm N: không tính vào tua N, vẫn là người CN của ngày
    for d in range(problem.n_days):
        for shift in ("D", "N"):
            team = [s for s in bundle.schedulable if not (shift == "N" and (s, d) in calls)]
            total = sum(x[s, d, shift] for s in team)
            lead_total = sum(x[s, d, shift] for s in team if s in leads)
            need = problem.need(shift, d)              # ngày sự kiện: nhiều người hơn ngày thường
            if with_slack and tiers:
                # thiếu người được tính theo từng chỗ cọc (add_tier_seats); ngày sự kiện thêm phần người bổ sung
                if need > problem.seats(shift):
                    extra = m.NewIntVar(0, need, f"extra_{shift}_{d}")
                    bundle.slack[f"extra_{shift}", d] = extra
                    m.Add(total + extra >= need)
            elif with_slack:
                short = m.NewIntVar(0, need, f"short_{shift}_{d}")
                lead_short = m.NewIntVar(0, 1, f"leadshort_{shift}_{d}")
                bundle.slack[f"{shift}", d] = short
                bundle.slack[f"lead_{shift}", d] = lead_short
                m.Add(total + short == need)
                m.Add(lead_total + lead_short >= int(cov["lead_per_shift"]))
            else:
                m.Add(total == need)                                   # đủ người mỗi tua
                m.Add(lead_total >= int(cov["lead_per_shift"]))        # mỗi tua có Lead
        cn_total = sum(x[s, d, "CN"] for s in inpatient) + problem.n_called_in(d)
        if with_slack:
            cn_short = m.NewIntVar(0, int(cov["CN_per_day"]), f"cnshort_{d}")
            bundle.slack["CN", d] = cn_short
            m.Add(cn_total + cn_short == int(cov["CN_per_day"]))
        else:
            m.Add(cn_total == int(cov["CN_per_day"]))                  # mỗi ngày 1 người CN

    if tiers:
        add_tier_seats(bundle, with_slack)

    if problem.min_hours_hard():
        # Giờ tối thiểu mỗi kỳ là bắt buộc (khoa bật, K5)
        lo, _ = problem.hours_range()
        for s in inpatient:
            hours = staff_hours_expr(bundle, s)
            if with_slack:
                short = m.NewIntVar(0, max(lo, 0), f"hshort_{s}")
                bundle.slack[f"hours|{s}", -1] = short
                m.Add(hours + short >= lo)
            else:
                m.Add(hours >= lo)

    if problem.min_week_hours_hard():
        # Giờ tối thiểu mỗi tuần trọn (Thứ 2 – Chủ nhật trong kỳ) là bắt buộc (V12)
        wlo, _ = problem.week_hours_range()
        for days in problem.full_weeks():
            for s in inpatient:
                hours = staff_hours_expr(bundle, s, days)
                if with_slack:
                    short = m.NewIntVar(0, wlo, f"wshort_{s}_{days[0]}")
                    bundle.slack[f"whours|{s}", days[0]] = short
                    m.Add(hours + short >= wlo)
                else:
                    m.Add(hours >= wlo)

    if hard["rest_after_N"]:
        for s in bundle.schedulable:
            if problem.before(s, 1) == "N":
                # Trực N ngày cuối tháng trước: ngày đầu kỳ nghỉ ban ngày (không D, AD); được N hoặc CN
                m.Add(bundle.work(s, 0, DAY_CODES) == 0)
            for d in range(problem.n_days - 1):
                # Sau ca N, hôm sau nghỉ ban ngày (không D, AD); được trực tiếp N hoặc CN đêm đó (khoa, 21/11)
                m.Add(x[s, d, "N"] + bundle.work(s, d + 1, DAY_CODES) <= 1)

    if hard.get("hc_leave_cover"):
        # Người hành chính nghỉ ngày làm việc nào thì khối nội trú có ít nhất bấy nhiêu người làm AD bù
        hc = [s.code for s in problem.staff if s.kind == FIXED and rs.is_hc(s.code)]
        for d in range(problem.n_days):
            if not problem.is_working_day(d):
                continue
            k = sum(1 for c in hc if problem.prefilled.get((c, d)) in rs.leave_codes)
            if not k:
                continue
            ad = sum(x[s, d, "AD"] for s in inpatient)
            if with_slack:
                short = m.NewIntVar(0, k, f"adcover_{d}")
                bundle.slack["ad_cover", d] = short
                m.Add(ad + short >= k)
            else:
                m.Add(ad >= k)
    return bundle


def add_tier_seats(bundle: ModelBundle, with_slack: bool) -> None:
    """Thay người theo cọc (kinh nghiệm) trong tua D/N.

    Mỗi tua có các chỗ cọc 1..n (n = số người tua ngày thường), mỗi chỗ một người. Người cọc k ngồi chỗ
    cọc k; khi thiếu người cọc k thì người thay ngồi vào chỗ đó, phải hợp cọc (seats_for).
    Không thay dây chuyền: có người cọc k trong tua thì chỗ cọc k do người cọc k ngồi; riêng người
    thay Lead (NV10) lên đứng đầu tua thì chỗ cọc của họ được người khác thay.
    Ngày sự kiện (tua đông hơn số chỗ): người vượt số chỗ là người bổ sung, không ngồi chỗ cọc nào.
    Người CN bị gọi vào làm N không thuộc tua N nên không xét cọc.
    """
    p, m, x = bundle.problem, bundle.model, bundle.x
    reserve_seats = [int(k) for k in p.ruleset["tiers"].get("reserve_slots", [3, 4])]
    staff = {s.code: s for s in p.staff}
    for d in range(p.n_days):
        for shift in ("D", "N"):
            n_seats = p.seats(shift)
            team = [c for c in bundle.schedulable if not (shift == "N" and (c, d) in p.called_in)]
            seat: dict[int, list[tuple[Staff, cp_model.IntVar]]] = {k: [] for k in range(1, n_seats + 1)}
            for code in team:
                s = staff[code]
                ks = seats_for(s, n_seats, reserve_seats)
                if not ks:
                    m.Add(x[code, d, shift] == 0)
                    continue
                ys = []
                for k in ks:
                    y = m.NewBoolVar(f"seat_{code}_{d}_{shift}_{k}")
                    seat[k].append((s, y))
                    ys.append(y)
                    if s.tier != k:
                        bundle.tier_moves.append(y)
                if p.need(shift, d) > n_seats:
                    m.Add(sum(ys) <= x[code, d, shift])     # ngày sự kiện: người vượt số chỗ là người bổ sung
                else:
                    m.Add(sum(ys) == x[code, d, shift])     # ngày thường: đi tua thì ngồi đúng 1 chỗ
            for k, holders in seat.items():
                if with_slack:
                    short = m.NewBoolVar(f"seatshort_{shift}_{d}_{k}")
                    bundle.slack[f"seat{k}_{shift}", d] = short
                    m.Add(sum(y for _, y in holders) + short == 1)
                else:
                    m.AddExactlyOne([y for _, y in holders])     # mỗi chỗ đúng 1 người
            lead_seat = {s.code: y for s, y in seat.get(1, [])}
            for k, holders in seat.items():
                own = [y for s, y in holders if s.tier == k]
                for code in team:
                    s = staff[code]
                    if s.tier != k:
                        continue
                    up = lead_seat.get(code) if k != 1 else None
                    if up is not None:
                        m.Add(sum(own) >= x[code, d, shift] - up)
                    else:
                        m.Add(sum(own) >= x[code, d, shift])
