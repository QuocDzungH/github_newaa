"""Giải thích bằng tiếng Việt khi không xếp được lịch.

1. precheck: đếm nhanh, bắt các trường hợp thiếu người rõ ràng trước khi giải.
2. diagnose: giải lại với 'cho phép thiếu người' (có phạt rất nặng) để chỉ ra
   ngày nào, tua nào thiếu bao nhiêu. Không tự nới quy tắc cho lịch thật:
   kết quả chẩn đoán chỉ để giải thích, không được xuất ra làm lịch.
"""
from __future__ import annotations

from ortools.sat.python import cp_model

from .models import INPATIENT, RESERVE, Problem


def _fmt(problem: Problem, d: int) -> str:
    wd = ["T.2", "T.3", "T.4", "T.5", "T.6", "T.7", "CN"][problem.days[d].weekday()]
    return f"ngày {problem.days[d]:%d/%m} ({wd})"


def precheck(problem: Problem) -> list[str]:
    leave = problem.ruleset.leave_codes
    pool = [s for s in problem.staff if s.kind in (INPATIENT, RESERVE)]
    msgs: list[str] = []
    if problem.n_days:
        for s in pool:
            pre = problem.prefilled.get((s.code, 0))
            if problem.before(s.code, 1) == "N" and pre in ("D", "AD"):
                msgs.append(f"{s.code} trực N ngày cuối tháng trước, nhưng ô {_fmt(problem, 0)} đã điền '{pre}'. "
                            f"Sau ca N hôm sau phải nghỉ ban ngày (không D, AD): sửa ô này.")
    # Các ô đã điền sẵn (có trong file hoặc người dùng nhập) mâu thuẫn với nhau
    for s in pool:
        for d in range(problem.n_days - 1):
            nxt = problem.prefilled.get((s.code, d + 1))
            if problem.prefilled.get((s.code, d)) == "N" and nxt in ("D", "AD"):
                msgs.append(f"{s.code} đã điền N {_fmt(problem, d)} và '{nxt}' {_fmt(problem, d + 1)}. "
                            f"Sau ca N hôm sau phải nghỉ ban ngày (không D, AD): sửa một trong hai ô.")
    if problem.ruleset["hard_rules"].get("tier_substitution") and "tiers" in problem.ruleset.data:
        from .validator import _tiers_fit          # cùng một định nghĩa "đúng cọc" với phần kiểm tra
        g = problem.ruleset["staff_groups"]
        seats = {int(k) for k in problem.ruleset["tiers"].get("reserve_slots", [3, 4])}
        for d in range(problem.n_days):
            for shift in ("D", "N"):
                n_seats = problem.seats(shift)
                team = [s for s in pool if problem.prefilled.get((s.code, d)) == shift
                        and not (shift == "N" and (s.code, d) in problem.called_in)]
                if team and len(team) <= max(n_seats, problem.need(shift, d)) and not _tiers_fit(
                        team, n_seats, g["lead_regex"], set(g["lead_substitutes"]), seats):
                    who = ", ".join(f"{s.code} ({'dự phòng' if s.tier is None else f'cọc {s.tier}'})" for s in team)
                    msgs.append(f"{_fmt(problem, d)}: tua {shift} đã điền sẵn {who}, không xếp được theo cọc "
                                f"(người thay chỉ được cùng cọc hoặc lệch 1 cọc). Sửa các ô này.")
    for d in range(problem.n_days):
        nd, nn = problem.need("D", d), problem.need("N", d)
        need = nd + nn
        free = [s for s in pool if problem.prefilled.get((s.code, d)) not in leave
                and (s.code, d) not in problem.blocked                  # người vừa trực N vẫn nhận được tua N
                and (s.code, d) not in problem.called_in]
        if len(free) < need:
            off = [s.code for s in pool if problem.prefilled.get((s.code, d)) in leave]
            ev = " (ngày sự kiện)" if problem.event(d) else ""
            msgs.append(f"{_fmt(problem, d)}{ev}: chỉ còn {len(free)} người đi làm được, cần {need} "
                        f"(tua D {nd} + tua N {nn}). Đang nghỉ: {', '.join(off) or 'không có'}.")
        free_leads = [s for s in free if s.can_lead]
        if len(free_leads) < 2:
            off_l = [s.code for s in pool if s.can_lead and problem.prefilled.get((s.code, d)) in leave]
            msgs.append(f"{_fmt(problem, d)}: chỉ còn {len(free_leads)} người đứng đầu tua được "
                        f"(Lead hoặc người thay Lead), cần 2 (1 cho tua D, 1 cho tua N). "
                        f"Đang nghỉ: {', '.join(off_l) or 'không có'}.")
    if problem.min_hours_hard():
        # Giờ tối thiểu bắt buộc: người có quá nhiều ngày nghỉ không tính giờ thì không đạt được dù xếp kín
        lo, _ = problem.hours_range()
        top = max(problem.ruleset.hours_of(c) for c in ("D", "N", "AD"))
        for s in pool:
            if s.kind != INPATIENT:
                continue
            ub = 0
            for d in range(problem.n_days):
                pre = problem.prefilled.get((s.code, d))
                ub += problem.ruleset.hours_of(pre) if pre is not None else (0 if (s.code, d) in problem.blocked else top)
            if ub < lo:
                msgs.append(f"{s.code}: xếp kín mọi ngày còn trống cũng chỉ được {ub} giờ, cần tối thiểu {lo} giờ "
                            f"(khoa đang bật giờ tối thiểu bắt buộc). Bớt ngày nghỉ không tính giờ hoặc tắt quy tắc này.")
    if problem.min_week_hours_hard():
        # Giờ tối thiểu mỗi tuần bắt buộc (V12): tuần có nhiều ngày nghỉ không tính giờ thì không đạt được
        wlo, _ = problem.week_hours_range()
        top = max(problem.ruleset.hours_of(c) for c in ("D", "N", "AD"))
        for days in problem.full_weeks():
            for s in pool:
                if s.kind != INPATIENT:
                    continue
                ub, off = 0, []
                for d in days:
                    pre = problem.prefilled.get((s.code, d))
                    if pre is not None:
                        ub += problem.ruleset.hours_of(pre)
                        if pre in leave and not problem.ruleset.hours_of(pre):
                            off.append(pre)
                    elif (s.code, d) not in problem.blocked:
                        ub += top
                if ub < wlo:
                    why = f" (đang nghỉ {len(off)} ngày không tính giờ: {', '.join(sorted(set(off)))})" if off else ""
                    msgs.append(f"{s.code} tuần {problem.days[days[0]]:%d/%m} – {problem.days[days[-1]]:%d/%m}: "
                                f"xếp kín các ngày còn trống cũng chỉ được {ub} giờ, cần tối thiểu {wlo} giờ{why}. "
                                f"Khoa đang bật giờ tối thiểu mỗi tuần bắt buộc.")
    return msgs


_LABELS = {"D": "tua D", "N": "tua N", "lead_D": "người đứng đầu tua D",
           "lead_N": "người đứng đầu tua N", "CN": "người CN",
           "extra_D": "người bổ sung cho tua D (ngày sự kiện)",
           "extra_N": "người bổ sung cho tua N (ngày sự kiện)",
           "ad_cover": "người nội trú làm AD bù cho người hành chính nghỉ",
           "sun_ad": "điều dưỡng nội trú làm AD (Chủ nhật, ngày lễ cần tối thiểu 1 người)"}


def _label(kind: str) -> str:
    if kind.startswith("seat"):                       # chỗ cọc k của tua D/N, ví dụ "seat3_D"
        k, shift = kind[4:].split("_", 1)
        if k == "1":
            return f"người đứng đầu tua {shift} (Lead hoặc người thay Lead)"
        return f"người cọc {k} cho tua {shift} (người cùng cọc hoặc cọc liền kề)"
    return _LABELS.get(kind, kind)


def diagnose(problem: Problem, time_limit: float = 20) -> list[str]:
    from .constraints import build_model   # chỉ phía solver dùng constraints

    bundle = build_model(problem, with_slack=True)
    # Thiếu người nặng hơn thiếu giờ (1 người thiếu = 100 giờ thiếu), để máy chỉ ra thiếu giờ
    # chỉ khi đủ người mà vẫn không đạt giờ tối thiểu.
    bundle.model.Minimize(sum((1 if kind.startswith(("hours|", "whours|")) else 100) * v
                              for (kind, _), v in bundle.slack.items()))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(time_limit)
    solver.parameters.num_search_workers = 8
    code = solver.Solve(bundle.model)
    if code not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return ["Không xếp được lịch, và chưa xác định được nguyên nhân cụ thể. "
                "Kiểm tra các ô đã điền sẵn có mâu thuẫn với nhau không (ví dụ ca N rồi hôm sau D, "
                "hoặc trong một tua có người lệch 2 cọc so với chỗ cần thay)."]
    msgs = []
    lo, _ = problem.hours_range()
    for (kind, d), var in sorted(bundle.slack.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        v = solver.Value(var)
        if v <= 0:
            continue
        if kind.startswith("hours|"):
            msgs.append(f"{kind.split('|', 1)[1]}: thiếu {v} giờ so với mức tối thiểu {lo} giờ của kỳ "
                        f"(khoa đang bật giờ tối thiểu bắt buộc).")
        elif kind.startswith("whours|"):
            wlo, _ = problem.week_hours_range()
            msgs.append(f"{kind.split('|', 1)[1]} tuần bắt đầu {problem.days[d]:%d/%m}: thiếu {v} giờ so với mức "
                        f"tối thiểu {wlo} giờ mỗi tuần (khoa đang bật bắt buộc).")
        else:
            msgs.append(f"{_fmt(problem, d)}: thiếu {v} {_label(kind)}.")
    if not msgs:
        msgs.append("Không thiếu người, nhưng các ô đã điền sẵn mâu thuẫn với quy tắc nghỉ sau ca N.")
    msgs.append("Gợi ý: duyệt lại đơn nghỉ của ngày đó, gọi người dự phòng (OUT4-5), "
                "hoặc bỏ bớt ô đã ghim. Hệ thống không tự nới quy tắc.")
    return msgs
