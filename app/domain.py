"""Nghiệp vụ của ứng dụng nhiều người dùng: tài khoản, vai trò theo khoa, kỳ lịch (Nháp / Đã chốt),
điều chỉnh sau chốt, yêu cầu nghỉ, đổi / nhường ca, thông báo, giờ thừa.

Quyền được kiểm tra ở đây (phía máy chủ), không dựa vào việc giao diện ẩn nút.
Không chứa logic xếp lịch: xếp và kiểm tra lịch vẫn gọi app.service (roster_core, io_excel).
"""
from __future__ import annotations

import hashlib
import hmac
import io
import json
import os
import secrets
import threading
import uuid
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from functools import lru_cache

from app import service as svc
from app import store
from roster_core import preferences as pf
from roster_core.models import INPATIENT, RESERVE, InputError, Violation
from roster_core.period import month_label, next_period, period_containing
from roster_core.validator import LOI, RULES

XEP = "XEP_LICH"
XEM = "XEM"
ROLES = (XEM, XEP)
MAX_FAILS = 5
SESSION_HOURS = 8
ANNUAL_LEAVE_DAYS = 12          # giả định: khoa chưa xác nhận
LEAVE_DEADLINE_DAY = 10         # hạn gửi: ngày 10 của tháng chứa ngày bắt đầu kỳ
WORK = ("D", "N", "AD", "CN", "1/2", "16")
HARD_RULES = [k for k in RULES if k.startswith("V")]
WD = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]


class Denied(PermissionError):
    """Người dùng không có quyền làm việc này."""


class NeedConfirm(Exception):
    """Thay đổi tạo lỗi quy tắc bắt buộc mới; cần người dùng tick xác nhận."""

    def __init__(self, errors: list[Violation]):
        super().__init__(f"{len(errors)} lỗi mới")
        self.errors = errors


class UserError(ValueError):
    """Dữ liệu người dùng nhập chưa đúng; thông báo nói rõ cần làm gì."""


def today() -> date:
    v = os.environ.get("SC04_TODAY")
    return date.fromisoformat(v) if v else date.today()


def ddmm(d: date) -> str:
    return f"{d:%d/%m}"


def wd(d: date) -> str:
    return WD[d.weekday()]


def show(code: str | None) -> str:
    return code or "nghỉ"


# ============================== Tài khoản và quyền ==============================

def _hash(pw: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 200_000).hex()


def random_password() -> str:
    cs = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    s = "".join(secrets.choice(cs) for _ in range(12))
    return f"{s[:4]}-{s[4:8]}-{s[8:]}"


def account(username: str) -> dict | None:
    return store.row("SELECT * FROM account WHERE username=?", username)


def accounts() -> list[dict]:
    return store.rows("SELECT * FROM account ORDER BY is_admin, username")


def _set_password(username: str, pw: str) -> None:
    salt = secrets.token_hex(16)
    store.run("UPDATE account SET pw_hash=?, salt=?, fails=0, locked=0 WHERE username=?", _hash(pw, salt), salt, username)


def login(username: str, pw: str) -> tuple[dict | None, str | None]:
    """Trả về (tài khoản, None) hoặc (None, thông báo lỗi)."""
    a = account(username.strip().lower())
    bad = f"Sai tên đăng nhập hoặc mật khẩu. Kiểm tra lại. Sai {MAX_FAILS} lần, tài khoản bị khóa."
    if a is None:
        return None, bad
    if not a["active"]:
        return None, "Tài khoản đang tắt. Nhờ quản trị bật lại."
    if a["locked"]:
        return None, "Tài khoản đang bị khóa vì nhập sai mật khẩu nhiều lần. Nhờ quản trị mở khóa."
    if not hmac.compare_digest(_hash(pw, a["salt"]), a["pw_hash"]):
        fails = a["fails"] + 1
        store.run("UPDATE account SET fails=?, locked=? WHERE username=?", fails, int(fails >= MAX_FAILS), a["username"])
        if fails >= MAX_FAILS:
            return None, f"Sai mật khẩu {MAX_FAILS} lần, tài khoản đã bị khóa. Nhờ quản trị mở khóa."
        return None, f"Sai tên đăng nhập hoặc mật khẩu. Còn {MAX_FAILS - fails} lần thử trước khi tài khoản bị khóa."
    store.run("UPDATE account SET fails=0 WHERE username=?", a["username"])
    return a, None


def assignments(username: str | None = None) -> list[dict]:
    if username:
        return store.rows("SELECT * FROM assignment WHERE username=? ORDER BY role DESC, dept", username)
    return store.rows("SELECT * FROM assignment ORDER BY dept, role DESC, username")


def assignment(username: str, dept_id: str) -> dict | None:
    return store.row("SELECT * FROM assignment WHERE username=? AND dept=?", username, dept_id)


def role_of(username: str, dept_id: str) -> str | None:
    a = assignment(username, dept_id)
    return a["role"] if a else None


def _need(actor: str, dept_id: str, role: str) -> None:
    acc = account(actor)
    if not acc or not acc["active"]:
        raise Denied("Phiên đăng nhập không còn hiệu lực. Đăng nhập lại.")
    if role_of(actor, dept_id) != role:
        raise Denied("Bạn không có quyền làm việc này ở khoa đang chọn. Nếu cần, nhờ quản trị gán vai trò.")


def _need_admin(actor: str) -> None:
    acc = account(actor)
    if not acc or not acc["active"] or not acc["is_admin"]:
        raise Denied("Chỉ quản trị mới làm được việc này.")


def _need_staff(actor: str, dept_id: str, staff: str) -> None:
    a = assignment(actor, dept_id)
    if not a or a["staff"] != staff:
        raise Denied("Bạn chỉ gửi hoặc trả lời yêu cầu của chính mình.")


def display(username: str) -> str:
    a = account(username)
    return a["display"] if a else username


# ---------- Quản trị ----------

# Chức danh: mỗi khoa có thể có lịch riêng cho từng chức danh (một "đơn vị lịch" = khoa + chức danh)
CHUC_DANH = {"BS": "Bác sĩ", "DD": "Điều dưỡng", "DS": "Dược sĩ"}


def _with_group(d: dict | None) -> dict | None:
    """Thêm khoa, chức danh và nhãn hiển thị ("Khoa Sản · Bác sĩ"). Đơn vị cũ chưa ghi chức danh: Điều dưỡng."""
    if d is None:
        return None
    g = store.row("SELECT khoa, chuc_danh FROM dept_group WHERE dept=?", d["id"])
    d["khoa"] = g["khoa"] if g else d["name"]
    d["chuc_danh"] = g["chuc_danh"] if g else "DD"
    d["cd_label"] = CHUC_DANH.get(d["chuc_danh"], d["chuc_danh"])
    d["label"] = f"{d['khoa']} · {d['cd_label']}"
    return d


def depts() -> list[dict]:
    """Mọi đơn vị lịch, theo khoa rồi chức danh."""
    order = list(CHUC_DANH)
    out = [_with_group(d) for d in store.rows("SELECT * FROM dept")]
    return sorted(out, key=lambda d: (d["khoa"].lower(), order.index(d["chuc_danh"]) if d["chuc_danh"] in order else 9))


def dept(dept_id: str) -> dict | None:
    return _with_group(store.row("SELECT * FROM dept WHERE id=?", dept_id))


def units_of_khoa(khoa: str) -> list[dict]:
    return [d for d in depts() if d["khoa"] == khoa]


def dept_ruleset_path(dept_id: str) -> str:
    """File quy tắc của khoa (khoa không có hoặc ghi mã sai thì dùng bộ mặc định)."""
    d = dept(dept_id)
    return svc.ruleset_path(d["ruleset"] if d else None)


def dept_ruleset(dept_id: str) -> dict:
    """Thông tin bộ quy tắc của khoa: mã, tên, phiên bản, có phải bộ mẫu chưa xác nhận không,
    và số điều kiện khoa đã tự chỉnh (n_custom)."""
    info = dict(svc.ruleset_info(svc.ruleset_id(dept_ruleset_path(dept_id))))
    info["n_custom"] = sum(1 for r in rule_params(dept_id) if r["changed"])
    return info


# ---------- Điều kiện xếp lịch khoa tự chỉnh (đè lên bộ quy tắc gốc) ----------

# (nhóm, đường dẫn trong ruleset, nhãn, kiểu, nhỏ nhất, lớn nhất, giải thích)
RULE_PARAMS = [
    ("Số người mỗi ca", "coverage.D_per_day", "Số người tua ngày (D)", int, 1, 10,
     "Bắt buộc: mỗi ngày đúng bấy nhiêu người ca D."),
    ("Số người mỗi ca", "coverage.N_per_day", "Số người tua đêm (N)", int, 1, 10,
     "Bắt buộc: mỗi đêm đúng bấy nhiêu người ca N."),
    ("Số người mỗi ca", "coverage.CN_per_day", "Số người trực gọi tại nhà (CN) mỗi ngày", int, 0, 5,
     "0 = khoa không có CN."),
    ("Số người mỗi ca", "coverage.lead_per_shift", "Số Lead tối thiểu mỗi tua", int, 0, 2,
     "0 = tua không bắt buộc có Lead."),
    ("Giờ làm", "hours_target.min_hours", "Giờ tối thiểu mỗi kỳ (tháng)", int, 0, 400,
     "Máy cố đạt, không bắt buộc; ai dưới mức có cảnh báo W1."),
    ("Giờ làm", "hours_target.max_hours", "Giờ tối đa mỗi kỳ (tháng)", int, 0, 400,
     "Máy cố đạt, không bắt buộc; ai vượt mức có cảnh báo W1."),
    ("Giờ làm", "hours_target.min_hours_per_week", "Giờ tối thiểu mỗi tuần", int, 0, 100,
     "Tính theo tuần trọn vẹn Thứ 2 – Chủ nhật trong kỳ, gồm cả giờ nghỉ phép. 0 = không áp dụng. Cảnh báo W6."),
    ("Giờ làm", "hours_target.max_hours_per_week", "Giờ tối đa mỗi tuần", int, 0, 100,
     "Như trên. 0 = không giới hạn."),
    ("Quy tắc khác", "hard_rules.inpatient_AD_on_sunday_holiday", "Số người nội trú làm AD ngày Chủ nhật, lễ", int, 0, 5,
     "Bắt buộc. 0 = không cần."),
    ("Quy tắc khác", "hard_rules.hc_leave_cover", "Khối nội trú làm AD bù khi người hành chính nghỉ", bool, 0, 1,
     "Bắt buộc khi bật."),
    ("Quy tắc khác", "hard_rules.tier_substitution", "Thay người theo cọc kinh nghiệm", bool, 0, 1,
     "Bắt buộc khi bật: người thay phải cùng cọc hoặc lệch 1 cọc."),
    ("Nguyện vọng", "preferences.max_per_staff", "Số nguyện vọng ca tối đa mỗi người mỗi kỳ", int, 0, 20,
     "0 = không nhận nguyện vọng."),
]


def _get_path(d: dict, path: str):
    for k in path.split("."):
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def _set_path(d: dict, path: str, value) -> None:
    keys = path.split(".")
    for k in keys[:-1]:
        d = d.setdefault(k, {})
    d[keys[-1]] = value


def _ov_json(dept_id: str) -> str:
    r = store.row("SELECT data FROM dept_rule WHERE dept=?", dept_id)
    return r["data"] if r and r["data"] not in ("", "{}") else ""


def dept_rules(dept_id: str):
    """Bộ quy tắc khoa đang dùng thật: file gốc cộng điều kiện khoa tự chỉnh."""
    return svc.ruleset(dept_ruleset_path(dept_id), _ov_json(dept_id))


def rule_params(dept_id: str) -> list[dict]:
    """Các điều kiện chỉnh được: giá trị gốc (theo bộ quy tắc), giá trị đang dùng, đã chỉnh chưa."""
    base = svc.ruleset(dept_ruleset_path(dept_id)).data
    cur = dept_rules(dept_id).data
    out = []
    for group, path, label, typ, lo, hi, help_ in RULE_PARAMS:
        b, c = _get_path(base, path), _get_path(cur, path)
        b = typ(b or 0) if typ is int else bool(b)
        c = typ(c or 0) if typ is int else bool(c)
        out.append({"group": group, "path": path, "label": label, "type": typ, "min": lo, "max": hi,
                    "help": help_, "base": b, "value": c, "changed": b != c})
    return out


def set_rule_params(actor: str, dept_id: str, values: dict) -> int:
    """Người xếp lịch của khoa chỉnh điều kiện. Chỉ lưu phần khác bộ quy tắc gốc. Trả về số điều kiện đã chỉnh."""
    _need(actor, dept_id, XEP)
    spec = {r["path"]: r for r in rule_params(dept_id)}
    clean = {}
    for path, v in values.items():
        r = spec.get(path)
        if r is None:
            raise UserError(f"Không chỉnh được mục {path}.")
        if r["type"] is bool:
            v = bool(v)
        else:
            try:
                v = int(v)
            except (TypeError, ValueError):
                raise UserError(f"“{r['label']}” phải là số nguyên.") from None
            if not r["min"] <= v <= r["max"]:
                raise UserError(f"“{r['label']}” phải từ {r['min']} đến {r['max']}.")
        clean[path] = v
    get = lambda p_: clean.get(p_, spec[p_]["value"])    # noqa: E731
    if get("hours_target.min_hours") > get("hours_target.max_hours"):
        raise UserError("Giờ tối thiểu mỗi kỳ đang lớn hơn giờ tối đa. Sửa lại một trong hai.")
    wlo, whi = get("hours_target.min_hours_per_week"), get("hours_target.max_hours_per_week")
    if wlo and whi and wlo > whi:
        raise UserError("Giờ tối thiểu mỗi tuần đang lớn hơn giờ tối đa. Sửa lại một trong hai.")
    over: dict = {}
    for path, r in spec.items():
        v = clean.get(path, r["value"])
        if v != r["base"]:
            _set_path(over, path, v)
    store.run("INSERT INTO dept_rule (dept, data, updated, by) VALUES (?,?,?,?) ON CONFLICT (dept) DO UPDATE SET "
              "data=excluded.data, updated=excluded.updated, by=excluded.by", dept_id,
              json.dumps(over, ensure_ascii=False, sort_keys=True), store.now(), display(actor))
    return sum(1 for path, r in spec.items() if clean.get(path, r["value"]) != r["base"])


def reset_rule_params(actor: str, dept_id: str) -> None:
    _need(actor, dept_id, XEP)
    store.run("DELETE FROM dept_rule WHERE dept=?", dept_id)


def rule_params_updated(dept_id: str) -> dict | None:
    return store.row("SELECT updated, by FROM dept_rule WHERE dept=?", dept_id)


def staff_names(dept_id: str) -> tuple[str, str]:
    """Tiền tố mã nhân sự giả lập của khoa (Lead, thành viên), theo bộ quy tắc; mặc định điều dưỡng."""
    v = dept_rules(dept_id).data.get("gia_lap_nhan_su") or {}
    return (v["lead"], v["member"]) if "lead" in v and "member" in v else ("LeadDD", "NV")


def _check_ruleset(rid: str) -> str:
    if rid not in {r["id"] for r in svc.rulesets()}:
        raise UserError("Không tìm thấy bộ quy tắc này trong thư mục rulesets/. Chọn bộ khác.")
    return rid


def add_dept(actor: str, name: str, ruleset: str, chuc_danh: str = "DD") -> str:
    """Thêm một đơn vị lịch: khoa `name` với chức danh `chuc_danh` (BS / DD / DS)."""
    _need_admin(actor)
    name = name.strip()
    if not name:
        raise UserError("Nhập tên khoa.")
    if chuc_danh not in CHUC_DANH:
        raise UserError("Chọn chức danh.")
    if any(d["khoa"].lower() == name.lower() and d["chuc_danh"] == chuc_danh for d in depts()):
        raise UserError(f"{name} đã có lịch {CHUC_DANH[chuc_danh]}. Chọn khoa hoặc chức danh khác.")
    unit_name = name if chuc_danh == "DD" else f"{name} · {CHUC_DANH[chuc_danh]}"
    if any(d["name"].lower() == unit_name.lower() for d in depts()):
        raise UserError("Đã có đơn vị trùng tên. Dùng tên khác.")
    did = "k" + uuid.uuid4().hex[:6]
    store.run("INSERT INTO dept (id, name, ruleset) VALUES (?,?,?)", did, unit_name, _check_ruleset(ruleset))
    store.run("INSERT INTO dept_group (dept, khoa, chuc_danh) VALUES (?,?,?)", did, name, chuc_danh)
    return did


def set_dept_ruleset(actor: str, dept_id: str, ruleset: str) -> None:
    """Đổi bộ quy tắc của khoa. Áp dụng cho mọi kỳ của khoa từ lần mở sau (kể cả kiểm tra kỳ đã chốt)."""
    _need_admin(actor)
    if dept(dept_id) is None:
        raise UserError("Không tìm thấy khoa này. Tải lại trang.")
    store.run("UPDATE dept SET ruleset=? WHERE id=?", _check_ruleset(ruleset), dept_id)


def dept_overview(dept_id: str) -> dict:
    """Tình hình một khoa cho trang tổng quan: kỳ hiện tại, việc đang chờ, số người được gán."""
    ps = periods(dept_id)
    t = today()
    cur = next((p for p in ps if p.has(t)), None)
    nxt = next((p for p in sorted(ps, key=lambda p: p.start) if p.start > t), None)
    asg = [a for a in assignments() if a["dept"] == dept_id]
    return {"periods": len(ps), "current": cur, "next": nxt,
            "xep": sum(1 for a in asg if a["role"] == XEP), "xem": sum(1 for a in asg if a["role"] == XEM),
            "pending": len(leaves(dept_id, status="pending")) + len(swaps(dept_id, status="wait_mgr"))}


def create_account(actor: str, username: str, display_name: str) -> str:
    """Tạo tài khoản với mật khẩu ngẫu nhiên; trả về mật khẩu (chỉ hiện một lần)."""
    _need_admin(actor)
    u = username.strip().lower()
    import re
    if not re.fullmatch(r"[a-z0-9._-]{3,30}", u):
        raise UserError("Tên đăng nhập 3–30 ký tự, chỉ chữ thường không dấu, số, dấu chấm, gạch.")
    if account(u):
        raise UserError("Tên đăng nhập đã có. Chọn tên khác.")
    if not display_name.strip():
        raise UserError("Nhập tên hiển thị.")
    pw = random_password()
    salt = secrets.token_hex(16)
    store.run("INSERT INTO account (username, display, pw_hash, salt) VALUES (?,?,?,?)",
              u, display_name.strip(), _hash(pw, salt), salt)
    return pw


def reset_password(actor: str, username: str) -> str:
    _need_admin(actor)
    pw = random_password()
    _set_password(username, pw)
    return pw


def unlock_account(actor: str, username: str) -> None:
    _need_admin(actor)
    store.run("UPDATE account SET locked=0, fails=0 WHERE username=?", username)


def set_active(actor: str, username: str, active: bool) -> None:
    _need_admin(actor)
    if username == actor:
        raise UserError("Không tắt được chính tài khoản đang dùng.")
    store.run("UPDATE account SET active=? WHERE username=?", int(active), username)


def assign(actor: str, username: str, dept_id: str, role: str, staff: str) -> None:
    _need_admin(actor)
    if role not in ROLES:
        raise UserError("Vai trò không hợp lệ.")
    if staff and store.row("SELECT 1 FROM assignment WHERE dept=? AND staff=? AND username<>?", dept_id, staff, username):
        raise UserError(f"Mã {staff} đã gán cho người khác trong khoa này. Chọn mã khác.")
    store.run("INSERT INTO assignment (username, dept, role, staff) VALUES (?,?,?,?) "
              "ON CONFLICT(username, dept) DO UPDATE SET role=excluded.role, staff=excluded.staff",
              username, dept_id, role, staff)


def unassign(actor: str, username: str, dept_id: str) -> None:
    _need_admin(actor)
    store.run("DELETE FROM assignment WHERE username=? AND dept=?", username, dept_id)


# ============================== Kỳ lịch ==============================

@dataclass
class Period:
    id: int
    dept: str
    start: date
    end: date
    status: str          # "draft" / "locked"
    locked_by: str | None
    locked_at: str | None
    name: str
    version: str
    solve_sec: float | None

    @property
    def locked(self) -> bool:
        return self.status == "locked"

    @property
    def label(self) -> str:
        return "Kỳ " + month_label([self.end]).removeprefix("Tháng ")

    @property
    def range(self) -> str:
        return f"{self.start:%d/%m/%Y} – {self.end:%d/%m/%Y}"

    @property
    def n(self) -> int:
        return (self.end - self.start).days + 1

    def day(self, i: int) -> date:
        return self.start + timedelta(days=i)

    def idx(self, d: date) -> int:
        return (d - self.start).days

    def has(self, d: date) -> bool:
        return self.start <= d <= self.end


def _period(r: dict) -> Period:
    return Period(r["id"], r["dept"], date.fromisoformat(r["start"]), date.fromisoformat(r["end"]), r["status"],
                  r["locked_by"], r["locked_at"], r["name"], r["version"], r["solve_sec"])


def periods(dept_id: str) -> list[Period]:
    """Mới nhất trước."""
    return [_period(r) for r in store.rows(
        "SELECT id, dept, start, end, status, locked_by, locked_at, name, version, solve_sec FROM period "
        "WHERE dept=? ORDER BY start DESC", dept_id)]


def period(pid: int) -> Period | None:
    r = store.row("SELECT id, dept, start, end, status, locked_by, locked_at, name, version, solve_sec "
                  "FROM period WHERE id=?", pid)
    return _period(r) if r else None


def period_of_day(dept_id: str, d: date) -> Period | None:
    return next((p for p in periods(dept_id) if p.has(d)), None)


def locked_periods(dept_id: str) -> list[Period]:
    """Cũ trước."""
    return sorted((p for p in periods(dept_id) if p.locked), key=lambda p: p.start)


def default_view_period(dept_id: str) -> Period | None:
    """Kỳ đã chốt chứa hôm nay, nếu không có thì kỳ đã chốt sắp tới, cuối cùng là kỳ mới nhất."""
    lp, t = locked_periods(dept_id), today()
    return next((p for p in lp if p.has(t)), None) or next((p for p in lp if p.start > t), None) or (lp[-1] if lp else None)


@lru_cache(maxsize=16)
def _base_doc(pid: int, digest: str, source: bytes, name: str, rs_path: str, ov: str) -> svc.RosterDoc:
    return svc.open_roster(name, source, ruleset_path=rs_path, overrides=ov)


def load_doc(pid: int) -> svc.RosterDoc:
    r = store.row("SELECT * FROM period WHERE id=?", pid)
    if r is None:
        raise UserError("Không tìm thấy kỳ lịch này. Tải lại trang.")
    base = _base_doc(pid, hashlib.sha1(r["source"]).hexdigest(), r["source"], r["name"], dept_ruleset_path(r["dept"]),
                     _ov_json(r["dept"]))
    return replace(base, grid=store.grid_from_json(r["grid"]), pinned=store.cells_from_json(r["pinned"]),
                   blocked=store.cells_from_json(r["blocked"]), fills=store.grid_from_json(r["fills"]),
                   version=r["version"], origin=r["origin"] or "file", note=r["note"] or "")


def adjusted(pid: int) -> set[tuple[str, int]]:
    r = store.row("SELECT adjusted FROM period WHERE id=?", pid)
    return store.cells_from_json(r["adjusted"]) if r else set()


def _write_doc(pid: int, doc: svc.RosterDoc, adjusted_cells: set | None = None, solve_sec: float | None = None) -> str:
    version = uuid.uuid4().hex[:12]
    sets = ["grid=?", "pinned=?", "blocked=?", "fills=?", "version=?"]
    args: list = [store.grid_to_json(doc.grid), store.cells_to_json(doc.pinned), store.cells_to_json(doc.blocked),
                  store.grid_to_json(doc.fills), version]
    if adjusted_cells is not None:
        sets.append("adjusted=?")
        args.append(store.cells_to_json(adjusted_cells))
    if solve_sec is not None:
        sets.append("solve_sec=?")
        args.append(solve_sec)
    store.run(f"UPDATE period SET {', '.join(sets)} WHERE id=?", *args, pid)
    return version


def _log(pid: int, actor: str, p: Period, changes: list[tuple[str, int, str | None, str | None]], reason: str) -> None:
    who = display(actor)
    for s, i, b, a in changes:
        store.run("INSERT INTO edit_log (period, at, by, staff, day, before, after, reason) VALUES (?,?,?,?,?,?,?,?)",
                  pid, store.now(), who, s, p.day(i).isoformat(), b or "", a or "", reason)


def edit_log(pid: int) -> list[dict]:
    return store.rows("SELECT * FROM edit_log WHERE period=? ORDER BY id DESC", pid)


def diff_grid(old: dict, new: dict) -> list[tuple[str, int, str | None, str | None]]:
    keys = set(old) | set(new)
    return sorted((s, i, old.get((s, i)), new.get((s, i))) for s, i in keys if old.get((s, i)) != new.get((s, i)))


def _insert_period(dept_id: str, doc: svc.RosterDoc, status: str = "draft", solve_sec: float | None = None,
                   locked_by: str | None = None) -> int:
    days = doc.days
    clash = next((p for p in periods(dept_id) if not (days[-1] < p.start or days[0] > p.end)), None)
    if clash:
        raise UserError(f"Trùng ngày với {clash.label} ({clash.range}). Chọn khoảng ngày khác.")
    return store.run(
        "INSERT INTO period (dept, start, end, status, locked_by, locked_at, name, source, grid, pinned, blocked, "
        "fills, origin, note, solve_sec, version) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        dept_id, days[0].isoformat(), days[-1].isoformat(), status, locked_by,
        store.now() if locked_by else None, doc.name, doc.source, store.grid_to_json(doc.grid),
        store.cells_to_json(doc.pinned), store.cells_to_json(doc.blocked), store.grid_to_json(doc.fills),
        doc.origin, doc.note, solve_sec, uuid.uuid4().hex[:12])


def create_next_period(actor: str, dept_id: str) -> int:
    _need(actor, dept_id, XEP)
    ps = periods(dept_id)
    base = load_doc(ps[0].id) if ps else None
    return _insert_period(dept_id, svc.new_month(base, today(), ruleset_path=dept_ruleset_path(dept_id),
                                                 dept_name=dept(dept_id)["label"], overrides=_ov_json(dept_id),
                                                 staff_names=staff_names(dept_id)))


def create_period_from_file(actor: str, dept_id: str, name: str, data: bytes) -> int:
    _need(actor, dept_id, XEP)
    if len(data) > 5 * 1024 * 1024:
        raise UserError("File lớn hơn 5 MB. Xóa các sheet không cần rồi tải lại.")
    try:
        doc = svc.open_roster(name, data, ruleset_path=dept_ruleset_path(dept_id), overrides=_ov_json(dept_id))
    except InputError as e:
        raise UserError("File không đúng mẫu. " + " ".join(e.errors[:3])) from e
    return _insert_period(dept_id, doc)


def create_synthetic_period(actor: str, dept_id: str, start: date, end: date) -> int:
    _need(actor, dept_id, XEP)
    if end < start:
        raise UserError("Ngày kết thúc phải sau ngày bắt đầu. Chọn lại ngày.")
    if (end - start).days > 61:
        raise UserError("Kỳ dài hơn 62 ngày. Chọn ngày kết thúc gần hơn.")
    from synthetic import generator as gen
    n = (end - start).days + 1
    data = svc._wb_bytes(gen.build(start, n, {}, dept=gen.dept_title(dept(dept_id)["label"]),
                                   names=staff_names(dept_id)))
    doc = svc.open_roster(f"Lich_truc_{start:%d%m%Y}_{end:%d%m%Y}.xlsx", data, origin="thang_moi",
                          note="Kỳ tạo từ nhân sự giả lập.", ruleset_path=dept_ruleset_path(dept_id),
                          overrides=_ov_json(dept_id))
    return _insert_period(dept_id, doc)


def save_draft(actor: str, pid: int, new_doc: svc.RosterDoc, reason: str = "", solve_sec: float | None = None) -> int:
    """Lưu lịch Nháp; trả về số ô đã đổi."""
    p = period(pid)
    _need(actor, p.dept, XEP)
    if p.locked:
        raise UserError("Kỳ này đã chốt. Sửa ở trang “Điều chỉnh sau chốt”, hoặc mở lại chốt trước.")
    old = load_doc(pid)
    ch = diff_grid(old.grid, new_doc.grid)
    _write_doc(pid, new_doc, solve_sec=solve_sec)
    _log(pid, actor, p, ch, reason)
    return len(ch)


def save_solve_time(pid: int, sec: float) -> None:
    store.run("UPDATE period SET solve_sec=? WHERE id=?", sec, pid)


def lock(actor: str, pid: int, confirm_errors: bool = False) -> None:
    p = period(pid)
    _need(actor, p.dept, XEP)
    errs = errors(load_doc(pid))
    if errs and not confirm_errors:
        raise NeedConfirm(errs)
    store.run("UPDATE period SET status='locked', locked_by=?, locked_at=? WHERE id=?", display(actor), store.now(), pid)


def unlock(actor: str, pid: int, reason: str) -> None:
    p = period(pid)
    _need(actor, p.dept, XEP)
    if not reason.strip():
        raise UserError("Nhập lý do mở lại chốt rồi bấm lại.")
    store.run("UPDATE period SET status='draft' WHERE id=?", pid)
    store.run("INSERT INTO edit_log (period, at, by, staff, day, before, after, reason) VALUES (?,?,?,?,?,?,?,?)",
              pid, store.now(), display(actor), "–", p.start.isoformat(), "", "", "Mở lại chốt: " + reason.strip())


# ============================== Kiểm tra và gợi ý ==============================

def errors(doc: svc.RosterDoc) -> list[Violation]:
    _, vs = svc.check(doc)
    return [v for v in vs if v.severity == LOI]


def _key(v: Violation) -> tuple:
    return (v.rule, v.staff, v.day)


Change = tuple[str, int, "str | None", "str | None"]      # (mã NV, chỉ số ngày, trước, sau)


def apply_changes(doc: svc.RosterDoc, changes: list[Change], pin: bool = True) -> svc.RosterDoc:
    grid, pinned, blocked = dict(doc.grid), set(doc.pinned), set(doc.blocked)
    for s, i, _, after in changes:
        grid.pop((s, i), None)
        pinned.discard((s, i))
        blocked.discard((s, i))
        if after:
            grid[(s, i)] = after
            if pin:
                pinned.add((s, i))
        elif pin:
            blocked.add((s, i))
    return replace(doc, grid=grid, pinned=pinned, blocked=blocked)


def new_errors(doc: svc.RosterDoc, changes: list[Change], base_errors: list[Violation] | None = None) -> list[Violation]:
    before = {_key(v) for v in (base_errors if base_errors is not None else errors(doc))}
    return [v for v in errors(apply_changes(doc, changes)) if _key(v) not in before]


def staff_info(doc: svc.RosterDoc) -> dict[str, object]:
    problem, _ = svc.check(doc)
    return {s.code: s for s in problem.staff}


def hours(doc: svc.RosterDoc, staff: str) -> int:
    rs = svc.rs(doc)
    return sum(rs.hours_of(doc.grid.get((staff, i))) for i in range(len(doc.days)))


@dataclass
class Candidate:
    staff: str
    current: str | None
    tier: int | None
    reserve: bool
    hours_after: int
    new_errors: list[Violation]
    notes: list[str]
    change: Change


def candidates(doc: svc.RosterDoc, day: int, shift: str, pre: list[Change] | None = None,
               exclude: set[str] | None = None, ref_tier: int | None = None, limit: int = 8) -> list[Candidate]:
    """Người có thể nhận ca `shift` ngày `day`, xếp người phù hợp nhất lên đầu:
    ít lỗi mới nhất, cùng cọc, tổng giờ gần định mức."""
    pre = pre or []
    exclude = exclude or set()
    info = staff_info(doc)
    base = errors(doc)
    after_pre = apply_changes(doc, pre)
    out: list[Candidate] = []
    rs = svc.rs(doc)
    quota = svc.check(doc)[0].monthly_quota()        # định mức giờ của kỳ, theo quy tắc của khoa
    for code, s in info.items():
        if code in exclude or s.kind not in (INPATIENT, RESERVE):
            continue
        cur = after_pre.grid.get((code, day))
        if cur not in (None, "AD"):
            continue
        ch = (code, day, cur, shift)
        ne = new_errors(doc, pre + [ch], base)
        h = hours(after_pre, code) - rs.hours_of(cur) + rs.hours_of(shift)
        notes = []
        if ref_tier and s.tier and s.tier != ref_tier:
            notes.append(f"Khác cọc ({ref_tier} → {s.tier})")
        if cur == "AD":
            notes.append("Đang làm AD hôm đó")
        if s.kind == RESERVE:
            notes.append("Người dự phòng")
        out.append(Candidate(code, cur, s.tier, s.kind == RESERVE, h, ne, notes, ch))
    out.sort(key=lambda c: (len(c.new_errors), abs((c.tier or 3.5) - (ref_tier or 3.5)), c.reserve, abs(c.hours_after - quota)))
    return out[:limit]


def _need_future(p: Period, changes: list[Change]) -> None:
    t = today()
    past = sorted({p.day(i) for _, i, _, _ in changes if p.day(i) < t})
    if past:
        raise UserError(f"Ngày {ddmm(past[0])} đã qua, không sửa được.")


def apply_after_lock(actor: str, pid: int, changes: list[Change], reason: str, confirm: bool = False) -> list[str]:
    """Áp dụng thay đổi vào kỳ đã chốt (không mở lại chốt). Trả về danh sách người được báo."""
    p = period(pid)
    _need(actor, p.dept, XEP)
    if not p.locked:
        raise UserError("Kỳ này chưa chốt. Sửa trực tiếp ở trang “Xếp / sửa lịch”.")
    if not changes:
        raise UserError("Không có ô nào thay đổi.")
    _need_future(p, changes)
    doc = load_doc(pid)
    changes = [(s, i, doc.grid.get((s, i)), a) for s, i, _, a in changes]      # lấy “trước” mới nhất
    ne = new_errors(doc, changes)
    if ne and not confirm:
        raise NeedConfirm(ne)
    adj = adjusted(pid) | {(s, i) for s, i, _, _ in changes}
    _write_doc(pid, apply_changes(doc, changes), adjusted_cells=adj)
    _log(pid, actor, p, changes, reason)
    by: dict[str, list[str]] = {}
    for s, i, b, a in changes:
        by.setdefault(s, []).append(f"{ddmm(p.day(i))} {show(b)} → {show(a)}")
    for s, items in by.items():
        notify(p.dept, s, "Lịch của bạn đã thay đổi: " + "; ".join(items) + ".")
    return list(by)


def replan(doc: svc.RosterDoc, p: Period, staff: str, d0: date, d1: date, code: str) -> list[Change]:
    """Máy đề xuất: đặt mã nghỉ cho `staff` từ d0 đến d1, mỗi ca D/N bị trống tìm một người thay
    (ít ô đổi nhất: mỗi ca trống chỉ đổi đúng một ô của người thay)."""
    if d1 < d0:
        raise UserError("Ngày kết thúc phải từ ngày bắt đầu trở đi.")
    tier = getattr(staff_info(doc).get(staff), "tier", None)
    ch: list[Change] = []
    for i in range(p.idx(max(d0, p.start)), p.idx(min(d1, p.end)) + 1):
        cur = doc.grid.get((staff, i))
        if cur != code:
            ch.append((staff, i, cur, code))
    for s, i, cur, _ in list(ch):
        if cur in ("D", "N"):
            c = candidates(doc, i, cur, pre=ch, exclude={staff}, ref_tier=tier, limit=1)
            if c:
                ch.append(c[0].change)
    return ch


# ============================== Ca trống do nghỉ ==============================

def vacancies(pid: int) -> list[dict]:
    return store.rows("SELECT * FROM vacancy WHERE period=? AND filled=0 ORDER BY day", pid)


def fill_vacancy(actor: str, vid: int, staff: str, confirm: bool = False) -> list[str]:
    v = store.row("SELECT * FROM vacancy WHERE id=?", vid)
    if not v or v["filled"]:
        raise UserError("Ca này đã có người thay. Tải lại trang.")
    p = period(v["period"])
    doc = load_doc(p.id)
    who = apply_after_lock(actor, p.id, [(staff, v["day"], doc.grid.get((staff, v["day"])), v["shift"])],
                           f"Điền ca trống do {v['left_staff']} nghỉ", confirm)
    store.run("UPDATE vacancy SET filled=1 WHERE id=?", vid)
    return who


# ============================== Thông báo ==============================

def notify(dept_id: str, staff: str, text: str) -> None:
    if staff:
        store.run("INSERT INTO notice (dept, staff, text, created) VALUES (?,?,?,?)", dept_id, staff, text, store.now())


def notices(dept_id: str, staff: str, unseen_only: bool = True) -> list[dict]:
    q = "SELECT * FROM notice WHERE dept=? AND staff=?" + (" AND seen=0" if unseen_only else "") + " ORDER BY id DESC"
    return store.rows(q, dept_id, staff)


def mark_seen(actor: str, dept_id: str, staff: str) -> None:
    _need_staff(actor, dept_id, staff)
    store.run("UPDATE notice SET seen=1 WHERE dept=? AND staff=?", dept_id, staff)


# ============================== Yêu cầu nghỉ ==============================

LEAVE_CODES = ("P", "NB", "M", "L", "B", "KH", "TL", "O")


def leave_deadline(d: date) -> date:
    start = period_containing(d)[0]
    return start.replace(day=LEAVE_DEADLINE_DAY)


def leaves(dept_id: str, staff: str | None = None, status: str | None = None) -> list[dict]:
    q, a = "SELECT * FROM leave_req WHERE dept=?", [dept_id]
    if staff:
        q += " AND staff=?"
        a.append(staff)
    if status:
        q += " AND status=?"
        a.append(status)
    out = store.rows(q + " ORDER BY id DESC", *a)
    for r in out:
        r["start_d"], r["end_d"] = date.fromisoformat(r["start"]), date.fromisoformat(r["end"])
    return out


def leave_range(r: dict) -> str:
    s, e = r["start_d"], r["end_d"]
    return ddmm(s) if s == e else f"{ddmm(s)} – {ddmm(e)} ({(e - s).days + 1} ngày)"


def submit_leave(actor: str, dept_id: str, staff: str, start: date, end: date, code: str, reason: str) -> bool:
    """Trả về True nếu gửi muộn."""
    _need_staff(actor, dept_id, staff)
    if code not in LEAVE_CODES:
        raise UserError("Chọn loại nghỉ.")
    if start <= today():
        raise UserError(f"Ngày {ddmm(start)} đã qua hoặc là hôm nay. Chọn từ ngày mai trở đi.")
    if end < start:
        raise UserError("Ngày kết thúc phải từ ngày bắt đầu trở đi.")
    p = period_of_day(dept_id, start)
    if p and end > p.end:
        raise UserError(f"Khoảng nghỉ vượt qua hết {p.label} ({ddmm(p.end)}). Gửi thành hai yêu cầu, mỗi kỳ một yêu cầu.")
    if p and p.locked:
        doc = load_doc(p.id)
        for k in range((end - start).days + 1):
            c = doc.grid.get((staff, p.idx(start) + k))
            if c in LEAVE_CODES:
                raise UserError(f"Ngày {ddmm(start + timedelta(days=k))} bạn đã có {c}. Chọn ngày khác.")
    for r in leaves(dept_id, staff):
        if r["status"] in ("pending", "approved") and not (end < r["start_d"] or start > r["end_d"]):
            raise UserError("Bạn đã có yêu cầu nghỉ trùng ngày. Rút yêu cầu cũ hoặc chọn ngày khác.")
    late = today() > leave_deadline(start)
    store.run("INSERT INTO leave_req (dept, staff, start, end, code, reason, created, status, late) "
              "VALUES (?,?,?,?,?,?,?,?,?)", dept_id, staff, start.isoformat(), end.isoformat(), code, reason.strip(),
              today().isoformat(), "pending", int(late))
    return late


def withdraw_leave(actor: str, lid: int) -> None:
    r = store.row("SELECT * FROM leave_req WHERE id=?", lid)
    _need_staff(actor, r["dept"], r["staff"])
    if r["status"] != "pending":
        raise UserError("Yêu cầu đã được xử lý, không rút được nữa.")
    store.run("UPDATE leave_req SET status='withdrawn' WHERE id=?", lid)


def annual_leave_used(dept_id: str, staff: str, year: int) -> int:
    n = 0
    for r in leaves(dept_id, staff, "approved"):
        if r["code"] == "P":
            n += sum(1 for k in range((r["end_d"] - r["start_d"]).days + 1)
                     if (r["start_d"] + timedelta(days=k)).year == year)
    return n


def leave_warnings(r: dict) -> list[str]:
    p = period_of_day(r["dept"], r["start_d"])
    out: list[str] = []
    if p is None:
        return out
    doc = load_doc(p.id)
    rs = svc.rs(doc)
    cov = {"D": int(rs["coverage"]["D_per_day"]), "N": int(rs["coverage"]["N_per_day"])}
    grid = dict(doc.grid)
    for k in range((r["end_d"] - r["start_d"]).days + 1):
        d = r["start_d"] + timedelta(days=k)
        if not p.has(d):
            continue
        i = p.idx(d)
        c = grid.get((r["staff"], i))
        if c in cov:
            left = sum(1 for (s, j), v in grid.items() if j == i and v == c) - 1
            if left < cov[c]:
                out.append(f"**{ddmm(d)} thiếu người:** ca {c} còn {left}/{cov[c]} nếu duyệt. Cần chọn người thay sau khi duyệt.")
        grid[(r["staff"], i)] = r["code"]
    info = staff_info(doc).get(r["staff"])
    if info is not None and info.kind == INPATIENT:
        h = sum(rs.hours_of(grid.get((r["staff"], i))) for i in range(p.n))
        lo, _ = svc.check(doc)[0].hours_range()
        if h < lo:
            out.append(f"**Thiếu giờ:** {r['staff']} còn {h}h sau khi nghỉ (dưới {lo}h).")
    if r["code"] == "P":
        used = annual_leave_used(r["dept"], r["staff"], r["start_d"].year)
        days = (r["end_d"] - r["start_d"]).days + 1
        if used + days > ANNUAL_LEAVE_DAYS:
            out.append(f"**Vượt phép năm:** {r['staff']} đã dùng {used} ngày, duyệt thêm {days} ngày thành "
                       f"{used + days}/{ANNUAL_LEAVE_DAYS} ngày.")
    return out


def decide_leave(actor: str, lid: int, approve: bool, note: str = "") -> str:
    r = store.row("SELECT * FROM leave_req WHERE id=?", lid)
    _need(actor, r["dept"], XEP)
    if r["status"] != "pending":
        raise UserError("Yêu cầu này đã được xử lý. Tải lại trang.")
    start, end = date.fromisoformat(r["start"]), date.fromisoformat(r["end"])
    rng = ddmm(start) if start == end else f"{ddmm(start)}–{ddmm(end)}"
    tail_note = f" Ghi chú: {note.strip()}" if note.strip() else ""
    store.run("UPDATE leave_req SET status=?, note=?, decided_by=?, decided_at=? WHERE id=?",
              "approved" if approve else "rejected", note.strip(), display(actor), store.now(), lid)
    if not approve:
        notify(r["dept"], r["staff"], f"Yêu cầu nghỉ {rng} không được duyệt.{tail_note}")
        return f"Đã từ chối. {r['staff']} đã nhận thông báo."
    p = period_of_day(r["dept"], start)
    if p is None:
        notify(r["dept"], r["staff"], f"Yêu cầu nghỉ {rng} đã được duyệt.{tail_note}")
        return "Đã duyệt. Kỳ chứa ngày nghỉ chưa được tạo; khi tạo kỳ, nhập ngày nghỉ vào bảng."
    doc = load_doc(p.id)
    ch = [(r["staff"], p.idx(start) + k, doc.grid.get((r["staff"], p.idx(start) + k)), r["code"])
          for k in range((end - start).days + 1) if p.has(start + timedelta(days=k))]
    ch = [c for c in ch if c[2] != c[3]]
    if not p.locked:
        _write_doc(p.id, apply_changes(doc, ch))
        _log(p.id, actor, p, ch, f"Duyệt nghỉ {r['code']}")
        notify(r["dept"], r["staff"], f"Yêu cầu nghỉ {rng} đã được duyệt.{tail_note}")
        return f"Đã duyệt và điền {r['code']} vào {p.label} (Nháp)."
    ch = [c for c in ch if p.day(c[1]) >= today()]
    vac = [(i, b) for _, i, b, _ in ch if b in ("D", "N")]
    if ch:
        apply_after_lock(actor, p.id, ch, f"Duyệt nghỉ {r['code']}", confirm=True)
    for i, shift in vac:
        store.run("INSERT INTO vacancy (period, day, shift, left_staff) VALUES (?,?,?,?)", p.id, i, shift, r["staff"])
    if tail_note:
        notify(r["dept"], r["staff"], f"Yêu cầu nghỉ {rng} đã được duyệt.{tail_note}")
    return (f"Đã duyệt nghỉ cho {r['staff']}. "
            + (f"{len(vac)} ca bị trống, chọn người thay ở “Điều chỉnh sau chốt” → “Nghỉ đã duyệt chưa điền”." if vac else ""))


# ============================== Nguyện vọng ca ==============================

def prefs(dept_id: str, staff: str | None = None, p: Period | None = None) -> list[dict]:
    """Nguyện vọng ca, cũ trước. Lọc theo người và/hoặc theo kỳ."""
    q, a = "SELECT * FROM pref WHERE dept=?", [dept_id]
    if staff:
        q += " AND staff=?"
        a.append(staff)
    if p is not None:
        q += " AND day BETWEEN ? AND ?"
        a += [p.start.isoformat(), p.end.isoformat()]
    out = store.rows(q + " ORDER BY day, staff", *a)
    for r in out:
        r["day_d"] = date.fromisoformat(r["day"])
    return out


def pref_map(p: Period) -> dict[tuple[str, int], str]:
    """Nguyện vọng của kỳ theo dạng bộ giải dùng: (mã NV, chỉ số ngày) -> loại."""
    return {(r["staff"], p.idx(r["day_d"])): r["kind"] for r in prefs(p.dept, p=p)}


def pref_status(p: Period, doc: svc.RosterDoc) -> list[dict]:
    """Từng nguyện vọng của kỳ kèm ca hiện có trên lịch `doc` và đã được đáp ứng chưa."""
    out = []
    for r in prefs(p.dept, p=p):
        code = doc.grid.get((r["staff"], p.idx(r["day_d"])))
        out.append({**r, "code": code, "met": pf.met(r["kind"], code)})
    return out


def pref_limit(dept_id: str) -> int:
    return pf.max_per_staff(dept_rules(dept_id))


def submit_pref(actor: str, dept_id: str, staff: str, day: date, kind: str, note: str = "") -> None:
    """Gửi (hoặc thay) nguyện vọng cho một ngày. Chỉ cho kỳ còn Nháp, từ ngày mai trở đi."""
    _need_staff(actor, dept_id, staff)
    if kind not in pf.KINDS:
        raise UserError("Chọn loại nguyện vọng.")
    if day <= today():
        raise UserError(f"Ngày {ddmm(day)} đã qua hoặc là hôm nay. Chọn từ ngày mai trở đi.")
    p = period_of_day(dept_id, day)
    if p is None:
        raise UserError(f"Chưa có kỳ lịch chứa ngày {ddmm(day)}. Chờ người xếp lịch tạo kỳ rồi gửi lại.")
    if p.locked:
        raise UserError(f"{p.label} đã chốt, không nhận nguyện vọng nữa. Cần đổi thì gửi yêu cầu nghỉ hoặc đổi ca.")
    mine = [r for r in prefs(dept_id, staff, p) if r["day_d"] != day]
    limit = pref_limit(dept_id)
    if len(mine) >= limit:
        raise UserError(f"Mỗi người gửi tối đa {limit} nguyện vọng mỗi kỳ. Rút bớt một nguyện vọng rồi gửi lại.")
    store.run("INSERT INTO pref (dept, staff, day, kind, note, created) VALUES (?,?,?,?,?,?) "
              "ON CONFLICT (dept, staff, day) DO UPDATE SET kind=excluded.kind, note=excluded.note, "
              "created=excluded.created", dept_id, staff, day.isoformat(), kind, note.strip(), store.now())


def withdraw_pref(actor: str, pref_id: int) -> None:
    r = store.row("SELECT * FROM pref WHERE id=?", pref_id)
    if r is None:
        raise UserError("Không tìm thấy nguyện vọng này. Tải lại trang.")
    _need_staff(actor, r["dept"], r["staff"])
    p = period_of_day(r["dept"], date.fromisoformat(r["day"]))
    if p is not None and p.locked:
        raise UserError(f"{p.label} đã chốt, không rút nguyện vọng được nữa.")
    store.run("DELETE FROM pref WHERE id=?", pref_id)


# ============================== Đổi / nhường ca ==============================

SWAP_STATUS = {"wait_peer": "Chờ đồng nghiệp đồng ý", "wait_mgr": "Chờ người xếp lịch duyệt", "approved": "Đã duyệt",
               "rejected": "Từ chối", "withdrawn": "Đã rút"}


def swaps(dept_id: str, **where) -> list[dict]:
    q, a = "SELECT * FROM swap_req WHERE dept=?", [dept_id]
    for k, v in where.items():
        q += f" AND {k}=?"
        a.append(v)
    out = store.rows(q + " ORDER BY id DESC", *a)
    for r in out:
        r["give_d"] = date.fromisoformat(r["give_day"])
        r["take_d"] = date.fromisoformat(r["take_day"]) if r["take_day"] else None
    return out


def swap_changes(doc: svc.RosterDoc, p: Period, r: dict) -> list[Change]:
    g = doc.grid
    ig = p.idx(r["give_d"])
    code = g.get((r["from_staff"], ig))
    ch: list[Change] = [(r["from_staff"], ig, code, None), (r["to_staff"], ig, g.get((r["to_staff"], ig)), code)]
    if r["take_d"]:
        it = p.idx(r["take_d"])
        c2 = g.get((r["to_staff"], it))
        ch += [(r["to_staff"], it, c2, None), (r["from_staff"], it, g.get((r["from_staff"], it)), c2)]
    return ch


def my_shifts(dept_id: str, staff: str, after: date | None = None) -> list[tuple[Period, int, date, str]]:
    """Ca D/N sắp tới của một người trong các kỳ đã chốt."""
    after = after or today()
    out = []
    for p in locked_periods(dept_id):
        doc = load_doc(p.id)
        for i in range(p.n):
            d = p.day(i)
            c = doc.grid.get((staff, i))
            if d > after and c in ("D", "N"):
                out.append((p, i, d, c))
    return out


def submit_swap(actor: str, dept_id: str, staff: str, to_staff: str, give: date, take: date | None, reason: str) -> None:
    _need_staff(actor, dept_id, staff)
    p = period_of_day(dept_id, give)
    if p is None or not p.locked:
        raise UserError("Chỉ đổi được ca trong lịch đã chốt.")
    if give <= today():
        raise UserError(f"Ngày {ddmm(give)} đã qua, không đổi được.")
    doc = load_doc(p.id)
    if doc.grid.get((staff, p.idx(give))) not in ("D", "N"):
        raise UserError("Chọn một ca D hoặc N của bạn.")
    c = doc.grid.get((to_staff, p.idx(give)))
    if c in ("D", "N"):
        raise UserError(f"{to_staff} đã làm ca {c} ngày {ddmm(give)}. Chọn đồng nghiệp khác.")
    if take is not None:
        if not p.has(take) or doc.grid.get((to_staff, p.idx(take))) not in ("D", "N"):
            raise UserError(f"Ngày nhận lại phải là một ca D/N của {to_staff} trong cùng kỳ.")
        if doc.grid.get((staff, p.idx(take))) in ("D", "N"):
            raise UserError(f"Ngày {ddmm(take)} bạn đã có ca. Chọn ngày khác hoặc chọn “Không nhận lại ca”.")
    if swaps(dept_id, from_staff=staff, give_day=give.isoformat(), status="wait_peer") or \
            swaps(dept_id, from_staff=staff, give_day=give.isoformat(), status="wait_mgr"):
        raise UserError("Ca này đã có yêu cầu đang chờ. Rút yêu cầu cũ trước.")
    store.run("INSERT INTO swap_req (dept, period, kind, from_staff, to_staff, give_day, take_day, reason, created, "
              "status) VALUES (?,?,?,?,?,?,?,?,?,?)", dept_id, p.id, "swap" if take else "give", staff, to_staff,
              give.isoformat(), take.isoformat() if take else None, reason.strip(), today().isoformat(), "wait_peer")


def withdraw_swap(actor: str, sid: int) -> None:
    r = store.row("SELECT * FROM swap_req WHERE id=?", sid)
    _need_staff(actor, r["dept"], r["from_staff"])
    if r["status"] not in ("wait_peer", "wait_mgr"):
        raise UserError("Yêu cầu đã được xử lý, không rút được nữa.")
    store.run("UPDATE swap_req SET status='withdrawn' WHERE id=?", sid)


def answer_swap(actor: str, sid: int, ok: bool) -> None:
    r = store.row("SELECT * FROM swap_req WHERE id=?", sid)
    _need_staff(actor, r["dept"], r["to_staff"])
    if r["status"] != "wait_peer":
        raise UserError("Yêu cầu này đã được trả lời hoặc đã rút.")
    if ok:
        store.run("UPDATE swap_req SET status='wait_mgr' WHERE id=?", sid)
    else:
        store.run("UPDATE swap_req SET status='rejected', decided_by=?, decided_at=? WHERE id=?",
                  display(actor), store.now(), sid)
        notify(r["dept"], r["from_staff"], f"{r['to_staff']} không nhận ca {ddmm(date.fromisoformat(r['give_day']))}. "
                                           "Chọn đồng nghiệp khác hoặc rút yêu cầu.")


def decide_swap(actor: str, sid: int, approve: bool, note: str = "", confirm: bool = False) -> str:
    r = swaps(store.row("SELECT dept FROM swap_req WHERE id=?", sid)["dept"], id=sid)[0]
    _need(actor, r["dept"], XEP)
    if r["status"] != "wait_mgr":
        raise UserError("Yêu cầu này đã được xử lý. Tải lại trang.")
    kind = "đổi"
    if not approve:
        store.run("UPDATE swap_req SET status='rejected', note=?, decided_by=?, decided_at=? WHERE id=?",
                  note.strip(), display(actor), store.now(), sid)
        for s in (r["from_staff"], r["to_staff"]):
            notify(r["dept"], s, f"Yêu cầu {kind} ca {ddmm(r['give_d'])} giữa {r['from_staff']} và {r['to_staff']} "
                                 f"không được duyệt." + (f" Ghi chú: {note.strip()}" if note.strip() else ""))
        return f"Đã từ chối. {r['from_staff']} và {r['to_staff']} đã nhận thông báo."
    p = period(r["period"])
    ch = swap_changes(load_doc(p.id), p, r)
    who = apply_after_lock(actor, p.id, ch, f"Duyệt {kind} ca" + (f": {note.strip()}" if note.strip() else ""), confirm)
    store.run("UPDATE swap_req SET status='approved', note=?, decided_by=?, decided_at=? WHERE id=?",
              note.strip(), display(actor), store.now(), sid)
    return f"Đã áp dụng {len(ch)} ô. Đã báo cho {', '.join(who)} trong ứng dụng."


def swap_slip(r: dict) -> bytes:
    """Phiếu đổi trực (Excel) cho một yêu cầu."""
    from openpyxl import Workbook
    from openpyxl.styles import Font
    wb = Workbook()
    ws = wb.active
    ws.title = "Phieu_doi_truc"
    ws["A1"] = "PHIẾU ĐỔI TRỰC" if r["kind"] == "swap" else "PHIẾU NHƯỜNG CA TRỰC"
    ws["A1"].font = Font(bold=True, size=14)
    lines = [("Người đề nghị", r["from_staff"]), ("Người nhận", r["to_staff"]),
             ("Ca đổi đi", f"{r['give_d']:%d/%m/%Y}"),
             ("Ca nhận lại", f"{r['take_d']:%d/%m/%Y}" if r["take_d"] else "Không (người nhận trực thay, không trả ca)"),
             ("Lý do", r["reason"] or ""), ("Trạng thái", SWAP_STATUS.get(r["status"], r["status"])),
             ("Người duyệt", r["decided_by"] or ""), ("Lúc duyệt", r["decided_at"] or ""),
             ("", ""), ("Chữ ký người đề nghị", ""), ("Chữ ký người nhận", ""), ("Chữ ký người xếp lịch", "")]
    for k, (a, b) in enumerate(lines, start=3):
        ws.cell(k, 1, a).font = Font(bold=True)
        ws.cell(k, 2, b)
    ws.column_dimensions["A"].width = 26
    ws.column_dimensions["B"].width = 40
    ws["A17"] = "Dữ liệu giả lập, dùng cho bản thử nghiệm."
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ============================== Lịch cá nhân, giờ thừa ==============================

SHIFT_TIME = {"D": ("0730", "1930"), "N": ("1930", "0730"), "AD": ("0800", "1700")}


def ics(dept_id: str, staff: str) -> bytes:
    """File .ics các ca đã chốt từ hôm nay trở đi (thêm vào lịch điện thoại)."""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//SC-04//Xep lich truc (gia lap)//VI", "CALSCALE:GREGORIAN"]
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    for p in locked_periods(dept_id):
        doc = load_doc(p.id)
        for i in range(p.n):
            d, c = p.day(i), doc.grid.get((staff, i))
            if d < today() or c not in SHIFT_TIME:
                continue
            a, b = SHIFT_TIME[c]
            end_day = d + timedelta(days=1) if c == "N" else d
            lines += ["BEGIN:VEVENT", f"UID:{p.id}-{staff}-{i}@sc04.local", f"DTSTAMP:{stamp}",
                      f"DTSTART:{d:%Y%m%d}T{a}00", f"DTEND:{end_day:%Y%m%d}T{b}00", f"SUMMARY:Ca {c}", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return ("\r\n".join(lines) + "\r\n").encode()


def overtime(dept_id: str) -> tuple[list[Period], dict[str, list[tuple[int, int, int]]]]:
    """Giờ thừa theo các kỳ đã chốt (cũ trước). Mỗi người: [(giờ làm, giờ thừa tháng, số dư cuối kỳ)].
    Giờ thừa tháng = giờ làm − định mức; số dư cuối kỳ = số dư đầu kỳ + giờ thừa tháng (giả định)."""
    ps = locked_periods(dept_id)
    out: dict[str, list[tuple[int, int, int]]] = {}
    for p in ps:
        doc = load_doc(p.id)
        problem, _ = svc.check(doc)
        quota = problem.monthly_quota()
        for s in problem.staff:
            if s.kind != INPATIENT:
                continue
            h = hours(doc, s.code)
            prev = out.get(s.code, [])
            bal = (prev[-1][2] if prev else 0) + h - quota
            out.setdefault(s.code, []).append((h, h - quota, bal))
    return ps, out


# ============================== Dữ liệu giả lập lần đầu ==============================

DEMO_PASSWORD = "demo"
DEMO_ACCOUNTS = [
    ("ddt.demo", "Điều dưỡng trưởng (giả lập)", False), ("tk.demo", "Trưởng khoa (giả lập)", False),
    ("nv3.demo", "Điều dưỡng NV3 (giả lập)", False), ("nv6.demo", "Điều dưỡng NV6 (giả lập)", False),
    ("nv9.demo", "Điều dưỡng NV9 (giả lập)", False), ("nv12.demo", "Điều dưỡng NV12 (giả lập)", False),
    ("admin.demo", "Quản trị (giả lập)", True), ("ddk.demo", "Điều dưỡng trưởng khối (giả lập)", False),
    ("bs.demo", "Bác sĩ trưởng khoa (giả lập)", False), ("bs3.demo", "Bác sĩ BS3 (giả lập)", False),
    ("ds.demo", "Dược sĩ trưởng khoa Dược (giả lập)", False)]
TEMPLATE_RULESET = "mau_dieu_duong_noi_tru"
# Các khoa giả lập: tên chung của khoa lâm sàng, không lấy từ danh sách khoa thật của bệnh viện nào.
# Chỉ Khoa Sản có bộ quy tắc đã khảo sát; các khoa khác dùng bộ quy tắc giả lập (rulesets/khoa_*_gia_lap.json)
# cho đến khi phỏng vấn xong.
DEMO_DEPTS = [("san", "Khoa Sản", svc.DEFAULT_RULESET_ID), ("nhi", "Khoa Nhi (giả lập)", "khoa_nhi_gia_lap"),
              ("noi", "Khoa Nội tổng hợp (giả lập)", "khoa_noi_gia_lap"),
              ("ngoai", "Khoa Ngoại tổng hợp (giả lập)", "khoa_ngoai_gia_lap"),
              ("hstc", "Khoa Hồi sức tích cực (giả lập)", "khoa_hstc_gia_lap"),
              ("capcuu", "Khoa Cấp cứu (giả lập)", "khoa_capcuu_gia_lap"),
              ("san_bs", "Khoa Sản · Bác sĩ", "bac_si_gia_lap"),
              ("noi_bs", "Khoa Nội tổng hợp (giả lập) · Bác sĩ", "bac_si_gia_lap"),
              ("duoc", "Khoa Dược (giả lập)", "duoc_si_gia_lap")]
# (đơn vị, khoa, chức danh) của dữ liệu giả lập
DEMO_GROUPS = [("san", "Khoa Sản", "DD"), ("san_bs", "Khoa Sản", "BS"), ("nhi", "Khoa Nhi (giả lập)", "DD"),
               ("noi", "Khoa Nội tổng hợp (giả lập)", "DD"), ("noi_bs", "Khoa Nội tổng hợp (giả lập)", "BS"),
               ("ngoai", "Khoa Ngoại tổng hợp (giả lập)", "DD"), ("hstc", "Khoa Hồi sức tích cực (giả lập)", "DD"),
               ("capcuu", "Khoa Cấp cứu (giả lập)", "DD"), ("duoc", "Khoa Dược (giả lập)", "DS")]
# Giá trị các bản demo trước gán cho khoa giả lập; còn đúng giá trị này nghĩa là quản trị chưa đổi,
# nên được chuyển sang bộ giả lập riêng của khoa.
_OLD_DEMO_RULESETS = {"khoa_san_dieu_duong v2", TEMPLATE_RULESET}
DEMO_ASSIGN = [("ddt.demo", "san", XEP, "LeadDD1"), ("ddt.demo", "nhi", XEM, ""), ("tk.demo", "san", XEP, ""),
               ("nv3.demo", "san", XEM, "NV3"), ("nv6.demo", "san", XEM, "NV6"), ("nv9.demo", "san", XEM, "NV9"),
               ("nv12.demo", "san", XEM, "NV12"), ("ddk.demo", "noi", XEP, ""), ("ddk.demo", "ngoai", XEP, ""),
               ("ddk.demo", "hstc", XEP, ""), ("ddk.demo", "capcuu", XEP, ""),
               ("tk.demo", "san_bs", XEP, ""), ("bs.demo", "san_bs", XEP, "LeadBS1"), ("bs.demo", "noi_bs", XEP, ""),
               ("bs3.demo", "san_bs", XEM, "BS3"), ("ds.demo", "duoc", XEP, "")]


def seed_demo(time_limit: float | None = None) -> None:
    """Tạo dữ liệu giả lập khi chạy lần đầu: 6 khoa, 8 tài khoản (mật khẩu demo); Khoa Sản có 3 kỳ lịch
    (kỳ chứa hôm nay và kỳ sau đã chốt, kỳ sau nữa còn Nháp) và vài yêu cầu mẫu; các khoa khác chưa có kỳ."""
    if not store.is_empty():
        return
    time_limit = time_limit or float(os.environ.get("SC04_SEED_TIME", "10"))
    _add_demo_depts()

    who = "Điều dưỡng trưởng (giả lập)"
    cur_days = period_containing(today())
    doc1 = svc.open_roster(f"Lich_truc_thang_{cur_days[-1].month}_{cur_days[-1].year}.xlsx",
                           svc.sample_bytes("binh_thuong", cur_days[0], len(cur_days)), origin="mau",
                           note="Dữ liệu giả lập.", ruleset_path=dept_ruleset_path("san"))
    out1 = svc.solve_doc(doc1, time_limit)
    doc1 = out1.doc or doc1
    p1 = _insert_period("san", doc1, "locked", out1.result.wall_time, locked_by=who)
    doc2 = svc.new_month(doc1, today())
    out2 = svc.solve_doc(doc2, time_limit)
    doc2 = out2.doc or doc2
    p2 = _insert_period("san", doc2, "locked", out2.result.wall_time, locked_by=who)
    p3 = _insert_period("san", svc.new_month(doc2, today()))
    _seed_requests(period(p1), period(p2))
    _seed_prefs(period(p3))


def _seed_requests(p1: Period, p2: Period) -> None:
    t = today()
    target = p1 if (p1.end - t).days >= 10 else p2
    doc = load_doc(target.id)
    fut = [i for i in range(target.n) if target.day(i) >= t + timedelta(days=3)]
    g = doc.grid.get
    sys_actor = "ddt.demo"

    def first(staff, codes, skip=()):
        return next((i for i in fut if g((staff, i)) in codes and i not in skip), None)

    # NV3: nghỉ P đã duyệt một ngày đang trực N -> ca trống chờ người thay, có thông báo
    i3 = first("NV3", ("N",))
    if i3 is not None:
        d = target.day(i3)
        store.run("INSERT INTO leave_req (dept, staff, start, end, code, reason, created, status, late) "
                  "VALUES ('san','NV3',?,?,'P','Đưa con đi khám.',?,'pending',0)", d.isoformat(), d.isoformat(),
                  (t - timedelta(days=3)).isoformat())
        lid = store.row("SELECT MAX(id) AS id FROM leave_req")["id"]
        decide_leave(sys_actor, lid, True)
        doc = load_doc(target.id)
        g = doc.grid.get
    # NV8: xin nghỉ 2 ngày đang có ca (chờ duyệt, gửi muộn)
    i8 = first("NV8", ("D", "N"))
    if i8 is not None and i8 + 1 < target.n:
        store.run("INSERT INTO leave_req (dept, staff, start, end, code, reason, created, status, late) "
                  "VALUES ('san','NV8',?,?,'P','Về quê đám cưới em gái.',?,'pending',?)",
                  target.day(i8).isoformat(), target.day(i8 + 1).isoformat(), (t - timedelta(days=2)).isoformat(),
                  int(t - timedelta(days=2) > leave_deadline(target.day(i8))))
    # NV2: nghỉ bù 1 ngày (chờ duyệt)
    i2 = first("NV2", ("D", "N"), skip={i8})
    if i2 is not None:
        store.run("INSERT INTO leave_req (dept, staff, start, end, code, reason, created, status, late) "
                  "VALUES ('san','NV2',?,?,'NB','Dùng giờ thừa kỳ trước.',?,'pending',0)",
                  target.day(i2).isoformat(), target.day(i2).isoformat(), (t - timedelta(days=10)).isoformat())
    # NV3 nhường một ca D cho đồng nghiệp hợp nhất (đồng nghiệp đã đồng ý, chờ người xếp lịch duyệt)
    for iD in [i for i in fut if g(("NV3", i)) in ("D", "N") and i != i3]:
        c = candidates(doc, iD, g(("NV3", iD)), pre=[("NV3", iD, g(("NV3", iD)), None)], exclude={"NV3"},
                       ref_tier=4, limit=4)
        c = [x for x in c if not x.new_errors and not x.reserve]
        if c:
            store.run("INSERT INTO swap_req (dept, period, kind, from_staff, to_staff, give_day, reason, created, status) "
                      "VALUES ('san',?, 'give', 'NV3', ?, ?, 'Việc gia đình.', ?, 'wait_mgr')",
                      target.id, c[0].staff, target.day(iD).isoformat(), (t - timedelta(days=1)).isoformat())
            break
    # NV12 nhờ NV3 nhận một ca D (chờ NV3 trả lời)
    i12 = next((i for i in fut if g(("NV12", i)) == "D" and g(("NV3", i)) in (None, "AD")
                and (i == 0 or g(("NV3", i - 1)) != "N")), None)
    if i12 is not None:
        store.run("INSERT INTO swap_req (dept, period, kind, from_staff, to_staff, give_day, reason, created, status) "
                  "VALUES ('san',?, 'give', 'NV12', 'NV3', ?, 'Con ốm.', ?, 'wait_peer')",
                  target.id, target.day(i12).isoformat(), t.isoformat())


def _seed_prefs(p: Period) -> None:
    """Vài nguyện vọng ca mẫu cho kỳ còn Nháp (nhân viên gửi trước khi xếp)."""
    sample = [("NV3", 3, pf.OFF, "Đưa con đi tiêm"), ("NV3", 10, pf.NO_N, ""), ("NV6", 5, pf.WANT_D, ""),
              ("NV6", 6, pf.WANT_D, ""), ("NV9", 12, pf.OFF, "Đám cưới bạn"), ("NV12", 8, pf.NO_N, "Học tối")]
    for staff, k, kind, note in sample:
        if k < p.n:
            store.run("INSERT OR IGNORE INTO pref (dept, staff, day, kind, note, created) VALUES (?,?,?,?,?,?)",
                      p.dept, staff, p.day(k).isoformat(), kind, note, store.now())


_seed_lock = threading.Lock()


def _add_demo_depts() -> None:
    """Thêm khoa, tài khoản và vai trò giả lập còn thiếu (không ghi đè thứ đã có hay quản trị đã sửa)."""
    for did, name, rid in DEMO_DEPTS:
        store.run("INSERT OR IGNORE INTO dept (id, name, ruleset) VALUES (?,?,?)", did, name, rid)
        if did != "san":
            store.run(f"UPDATE dept SET ruleset=? WHERE id=? AND ruleset IN ({','.join('?' * len(_OLD_DEMO_RULESETS))})",
                      rid, did, *sorted(_OLD_DEMO_RULESETS))
    for did, khoa, cd in DEMO_GROUPS:
        if dept(did) is not None:
            store.run("INSERT OR IGNORE INTO dept_group (dept, khoa, chuc_danh) VALUES (?,?,?)", did, khoa, cd)
    for u, name, admin in DEMO_ACCOUNTS:
        if account(u) is None:
            salt = secrets.token_hex(16)
            store.run("INSERT INTO account (username, display, pw_hash, salt, is_admin) VALUES (?,?,?,?,?)",
                      u, name, _hash(DEMO_PASSWORD, salt), salt, int(admin))
    have = {d["id"] for d in depts()}
    for u, d, r, s in DEMO_ASSIGN:
        if d in have:
            store.run("INSERT OR IGNORE INTO assignment (username, dept, role, staff) VALUES (?,?,?,?)", u, d, r, s)


_upgraded = False


def ensure_seeded() -> None:
    """Gọi được từ nhiều phiên cùng lúc: chỉ một phiên tạo dữ liệu, các phiên khác chờ.
    Dữ liệu demo tạo từ bản cũ (chỉ 2 khoa) được bổ sung các khoa giả lập mới, một lần mỗi lần chạy."""
    global _upgraded
    with _seed_lock:
        if store.is_empty():
            seed_demo()
        elif not _upgraded and dept("san") is not None:
            _add_demo_depts()
        _upgraded = True


def next_period_days(dept_id: str) -> list[date]:
    ps = periods(dept_id)
    return next_period([ps[0].start, ps[0].end]) if ps else period_containing(today())
