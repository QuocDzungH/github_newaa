"""Interface chung của bộ xếp lịch và bản cài đặt dùng OR-Tools CP-SAT.

Giao diện (CLI, Streamlit, sau này FastAPI) chỉ gọi solve(). Có thể thay
CpSatOptimizer bằng thuật toán khác mà không sửa giao diện.
"""
from __future__ import annotations

import time
from typing import Protocol

from ortools.sat.python import cp_model

from . import explain
from .constraints import build_model
from .models import FEASIBLE, INFEASIBLE, MODEL_INVALID, OPTIMAL, UNKNOWN, Problem, Result
from .objective import add_objective


class Optimizer(Protocol):
    def solve(self, problem: Problem, time_limit: float | None = None) -> Result: ...


_STATUS = {
    cp_model.OPTIMAL: OPTIMAL,
    cp_model.FEASIBLE: FEASIBLE,
    cp_model.INFEASIBLE: INFEASIBLE,
    cp_model.UNKNOWN: UNKNOWN,
    cp_model.MODEL_INVALID: MODEL_INVALID,
}


class CpSatOptimizer:
    def solve(self, problem: Problem, time_limit: float | None = None) -> Result:
        start = time.perf_counter()
        pre = explain.precheck(problem)
        if pre:
            return Result(status=INFEASIBLE, wall_time=time.perf_counter() - start, explanations=pre)

        bundle = build_model(problem)
        add_objective(bundle)
        cfg = problem.ruleset["solver"]
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = float(time_limit or cfg["time_limit_seconds"])
        solver.parameters.num_search_workers = int(cfg["workers"])
        solver.parameters.random_seed = int(cfg["seed"])
        code = solver.Solve(bundle.model)
        status = _STATUS.get(code, UNKNOWN)

        result = Result(status=status, wall_time=time.perf_counter() - start)
        if status in (OPTIMAL, FEASIBLE):
            result.objective = solver.ObjectiveValue()
            result.grid = assemble_grid(problem, lambda s, d, c: solver.Value(bundle.x[s, d, c]))
        elif status == INFEASIBLE:
            result.explanations = explain.diagnose(problem, time_limit=solver.parameters.max_time_in_seconds)
        return result


def assemble_grid(problem: Problem, value) -> dict[tuple[str, int], str]:
    """Ghép lịch đầy đủ: ô đã điền sẵn giữ nguyên, ô còn lại lấy từ solver."""
    grid: dict[tuple[str, int], str] = dict(problem.prefilled)
    sched = {s.code for s in problem.staff if s.kind != "co_dinh"}
    for s in sched:
        for d in range(problem.n_days):
            if (s, d) in grid:
                continue
            for c in ("D", "N", "AD", "CN"):
                try:
                    if value(s, d, c):
                        grid[s, d] = c
                        break
                except KeyError:
                    continue
    return grid


def solve(problem: Problem, time_limit: float | None = None, optimizer: Optimizer | None = None) -> Result:
    return (optimizer or CpSatOptimizer()).solve(problem, time_limit)
