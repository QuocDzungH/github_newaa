"""Nghiệp vụ của ứng dụng nhiều người dùng: tài khoản, phiên đăng nhập, vai trò theo khoa, kỳ lịch
(Nháp / Đã chốt), danh sách nhân sự, điều chỉnh sau chốt, yêu cầu nghỉ, đổi / nhường ca, thông báo,
sổ giờ thừa (nghỉ bù), ngày phép năm, ngày lễ, ngày sự kiện, CN bị gọi vào trực, sao lưu dữ liệu.

Quyền được kiểm tra ở đây (phía máy chủ), không dựa vào việc giao diện ẩn nút.
Thao tác ghi nhiều bảng chạy trong một giao dịch (store.transaction): lỗi giữa chừng thì không ghi gì.
Không chứa logic xếp lịch: xếp và kiểm tra lịch vẫn gọi app.service (roster_core, io_excel).
"""
from __future__ import annotations

import hashlib
import hmac
import io
import json
import os
import re
import secrets
import threading
import uuid
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from functools import lru_cache

from app import service as svc
from app import store
from io_excel.template import CN_CALL_FILL
from roster_core import preferences as pf
from roster_core.models import INPATIENT, RESERVE, InputError, Violation
from roster_core.period import month_label, next_period, period_containing
from roster_core.validator import LOI, RULES

XEP = "XEP_LICH"
XEM = "XEM"
ROLES = (XEM, XEP)
MAX_FAILS = 5
LOCK_MINUTES = 15               # sai mật khẩu MAX_FAILS lần thì khóa chừng này phút (quản trị mở được sớm hơn)
MIN_PASSWORD = 8
SESSION_HOURS = 8
ANNUAL_LEAVE_DAYS = 12          # giả định: khoa chưa xác nhận (chỉnh ở "Điều kiện xếp lịch")
LEAVE_DEADLINE_DAY = 10         # hạn gửi: ngày 10 của tháng chứa ngày bắt đầu kỳ
WORK = ("D", "N", "AD", "CN", "1/2", "16")
HARD_RULES = [k for k in RULES if k.startswith("V")]
WD = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]
CODE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_.\-]{0,19}$")


class Denied(PermissionError):
    """Người dùng không có quyền làm việc này."""


class NeedConfirm(Exception):
    """Thay đổi tạo lỗi quy tắc bắt buộc mới; cần người dùng tick xác nhận."""

    def __init__(self, errors: list[Violation]):
        super().__init__(f"{len(errors)} lỗi mới")
        self.errors = errors


class UserError(ValueError):
    """Dữ liệu người dùng nhập chưa đúng; thông báo nói rõ cần làm gì."""


class Conflict(UserError):
    """Người khác vừa lưu kỳ này sau khi bạn mở; lưu tiếp sẽ ghi đè thay đổi của họ."""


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
    store.run("UPDATE account SET pw_hash=?, salt=?, fails=0, locked=0, locked_at=NULL WHERE username=?",
              _hash(pw, salt), salt, username)


def _stamp() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _lock_left(a: dict) -> int | None:
    """Số phút còn khóa (do sai mật khẩu); 0 = đã hết hạn khóa; None = khóa không có hạn (quản trị phải mở)."""
    if not a["locked_at"]:
        return None
    left = datetime.fromisoformat(a["locked_at"]) + timedelta(minutes=LOCK_MINUTES) - datetime.now()
    return max(0, -(-int(left.total_seconds()) // 60))


def login(username: str, pw: str) -> tuple[dict | None, str | None]:
    """Trả về (tài khoản, None) hoặc (None, thông báo lỗi)."""
    bad = (f"Sai tên đăng nhập hoặc mật khẩu. Kiểm tra lại. Sai {MAX_FAILS} lần, "
           f"tài khoản bị khóa {LOCK_MINUTES} phút.")
    with store.transaction():
        a = account(username.strip().lower())
        if a is None:
            return None, bad
        if not a["active"]:
            return None, "Tài khoản đang tắt. Nhờ quản trị bật lại."
        if a["locked"]:
            left = _lock_left(a)
            if left == 0:                                # hết thời gian khóa: tự mở
                store.run("UPDATE account SET locked=0, fails=0, locked_at=NULL WHERE username=?", a["username"])
                a = account(a["username"])
            elif left is None:
                return None, "Tài khoản đang bị khóa. Nhờ quản trị mở khóa."
            else:
                return None, (f"Tài khoản đang bị khóa vì nhập sai mật khẩu nhiều lần. Thử lại sau {left} phút, "
                              "hoặc nhờ quản trị mở khóa.")
        if not hmac.compare_digest(_hash(pw, a["salt"]), a["pw_hash"]):
            fails = a["fails"] + 1
            locked = fails >= MAX_FAILS
            store.run("UPDATE account SET fails=?, locked=?, locked_at=? WHERE username=?", fails, int(locked),
                      _stamp() if locked else None, a["username"])
            if locked:
                return None, (f"Sai mật khẩu {MAX_FAILS} lần, tài khoản đã bị khóa {LOCK_MINUTES} phút. "
                              "Thử lại sau, hoặc nhờ quản trị mở khóa.")
            return None, f"Sai tên đăng nhập hoặc mật khẩu. Còn {MAX_FAILS - fails} lần thử trước khi tài khoản bị khóa."
        store.run("UPDATE account SET fails=0 WHERE username=?", a["username"])
        return a, None


def check_new_password(username: str, new: str, old: str | None = None) -> None:
    """Mật khẩu mới: ít nhất MIN_PASSWORD ký tự, không chứa tên đăng nhập, khác mật khẩu cũ."""
    name = username.split(".")[0].lower()
    if len(new) < MIN_PASSWORD:
        raise UserError(f"Mật khẩu mới cần ít nhất {MIN_PASSWORD} ký tự.")
    if username.lower() in new.lower() or (len(name) >= 3 and name in new.lower()):
        raise UserError("Mật khẩu mới không được chứa tên đăng nhập. Chọn mật khẩu khác.")
    if old is not None and new == old:
        raise UserError("Mật khẩu mới phải khác mật khẩu hiện tại.")


def change_password(actor: str, old: str, new: str, keep_token: str | None = None) -> None:
    """Người dùng tự đổi mật khẩu. Các phiên đăng nhập khác của người này bị đăng xuất."""
    with store.transaction():
        a = account(actor)
        if not a or not a["active"]:
            raise Denied("Phiên đăng nhập không còn hiệu lực. Đăng nhập lại.")
        if not hmac.compare_digest(_hash(old, a["salt"]), a["pw_hash"]):
            raise UserError("Mật khẩu hiện tại chưa đúng. Nhập lại.")
        check_new_password(actor, new, old)
        _set_password(actor, new)
        revoke_sessions(actor, except_token=keep_token)


# ---------- Phiên đăng nhập (giữ đăng nhập khi tải lại trang) ----------

def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_session(username: str, hours: int = SESSION_HOURS) -> tuple[str, datetime]:
    """Tạo phiên đăng nhập; trả về (mã phiên, giờ hết hạn). CSDL chỉ lưu mã băm của mã phiên."""
    token = secrets.token_urlsafe(32)
    exp = (datetime.now() + timedelta(hours=hours)).replace(microsecond=0)
    with store.transaction():
        store.run("DELETE FROM session WHERE expires < ?", _stamp())
        store.run("INSERT INTO session (token_hash, username, created, expires) VALUES (?,?,?,?)",
                  _token_hash(token), username, _stamp(), exp.isoformat())
    return token, exp


def session_info(token: str | None) -> dict | None:
    """Phiên còn hiệu lực: {"username", "expires" (datetime), "dept"}; None nếu không có, hết hạn,
    đã đăng xuất, hoặc tài khoản đã tắt / bị khóa."""
    if not token:
        return None
    r = store.row("SELECT * FROM session WHERE token_hash=?", _token_hash(token))
    if r is None:
        return None
    exp = datetime.fromisoformat(r["expires"])
    a = account(r["username"])
    if exp <= datetime.now() or a is None or not a["active"] or a["locked"]:
        return None
    return {"username": r["username"], "expires": exp, "dept": r["dept"]}


def set_session_dept(token: str | None, dept_id: str | None) -> None:
    if token:
        store.run("UPDATE session SET dept=? WHERE token_hash=?", dept_id, _token_hash(token))


def end_session(token: str | None) -> None:
    if token:
        store.run("DELETE FROM session WHERE token_hash=?", _token_hash(token))


def revoke_sessions(username: str, except_token: str | None = None) -> int:
    """Đăng xuất người dùng khỏi mọi nơi (trừ phiên except_token). Trả về số phiên đã hủy."""
    keep = _token_hash(except_token) if except_token else ""
    with store.transaction():
        n = store.row("SELECT COUNT(*) AS n FROM session WHERE username=? AND token_hash<>?", username, keep)["n"]
        store.run("DELETE FROM session WHERE username=? AND token_hash<>?", username, keep)
    return n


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
CHUC_DANH = {"DD": "Điều dưỡng", "BS": "Bác sĩ", "DS": "Dược sĩ"}       # thứ tự hiện ở bước chọn lịch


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
     "Tính theo tuần trọn vẹn Thứ 2 – Chủ nhật trong kỳ, gồm cả giờ nghỉ phép. 0 = không áp dụng. "
     "Bắt buộc khi bật ô bên dưới (lỗi V12), nếu không chỉ cảnh báo W6."),
    ("Giờ làm", "hard_rules.min_week_hours_hard", "Giờ tối thiểu mỗi tuần là bắt buộc", bool, 0, 1,
     "Bật: máy không trả về lịch có người nội trú dưới giờ tối thiểu trong một tuần trọn (lỗi V12). "
     "Tắt: chỉ cảnh báo W6. Mặc định bật 44 giờ (đã chốt 27/11/2026). Tuần có ngày nghỉ ốm, thai sản... "
     "chưa có ngoại lệ."),
    ("Giờ làm", "hours_target.max_hours_per_week", "Giờ tối đa mỗi tuần", int, 0, 100,
     "Như trên. 0 = không giới hạn."),
    ("Giờ làm", "hard_rules.min_hours_hard", "Giờ tối thiểu mỗi kỳ là bắt buộc", bool, 0, 1,
     "Bật: máy không trả về lịch có người nội trú dưới giờ tối thiểu (lỗi V11). Tắt: chỉ cảnh báo W1. "
     "Giả định theo góp ý 18/11 (K5), khoa chưa xác nhận."),
    ("Quy tắc khác", "hard_rules.inpatient_AD_on_sunday_holiday", "Số người nội trú làm AD ngày Chủ nhật, lễ", int, 0, 5,
     "Bắt buộc. 0 = không cần."),
    ("Quy tắc khác", "hard_rules.hc_leave_cover", "Khối nội trú làm AD bù khi người hành chính nghỉ", bool, 0, 1,
     "Bắt buộc khi bật."),
    ("Quy tắc khác", "hard_rules.tier_substitution", "Thay người theo cọc kinh nghiệm", bool, 0, 1,
     "Bắt buộc khi bật: người thay phải cùng cọc hoặc lệch 1 cọc."),
    ("Nguyện vọng", "preferences.max_per_staff", "Số nguyện vọng ca tối đa mỗi người mỗi kỳ", int, 0, 20,
     "0 = không nhận nguyện vọng."),
    ("Giờ thừa, nghỉ bù", "ot_ledger.solver_uses_balance", "Máy xếp ít giờ hơn cho người còn giờ thừa (ưu tiên nghỉ bù)",
     bool, 0, 1, "Bật: khi bấm Xếp lịch, người còn giờ thừa được đặt mục tiêu giờ thấp hơn, nhưng không dưới giờ "
                 "tối thiểu mỗi kỳ. Giả định, khoa chưa trả lời câu 2.2."),
    ("Giờ thừa, nghỉ bù", "ot_ledger.max_payback_hours", "Giờ nghỉ bù tối đa máy xếp cho một người mỗi kỳ", int, 0, 96,
     "Dùng khi bật dòng trên."),
    ("Giờ thừa, nghỉ bù", "ot_ledger.deadline_month", "Hạn nghỉ bù giờ thừa của năm trước: hết kỳ tháng", int, 1, 12,
     "Giờ thừa năm X còn lại sau kỳ tháng này của năm X+1 được báo quá hạn (chỉ cảnh báo). "
     "Khoa nói “trả trước tháng 3”; giả định là hết kỳ tháng 3."),
    ("Nghỉ phép", "leave_policy.annual_days", "Số ngày phép năm", int, 0, 30,
     "Theo năm dương lịch, không cộng phép tồn năm trước (giả định)."),
    ("Nghỉ phép", "leave_policy.seniority_step_years", "Cứ đủ bao nhiêu năm làm việc thì thêm 1 ngày phép", int, 0, 20,
     "0 = không cộng theo thâm niên. Cần nhập năm vào làm của từng người ở trang “Nhân sự”."),
    ("Nghỉ phép", "leave_policy.seniority_repeat", "Cộng thêm mỗi lần đủ số năm trên (tắt: chỉ cộng 1 lần)", bool, 0, 1,
     "Bộ luật Lao động: cứ đủ 5 năm thêm 1 ngày. Khoa còn hỏi cộng một lần hay mỗi 5 năm (câu 6.1)."),
    ("Nghỉ phép", "leave_policy.deadline_day", "Hạn gửi đơn nghỉ: ngày trong tháng bắt đầu kỳ", int, 1, 28,
     "Đơn gửi sau hạn vẫn được nhận, có nhãn “Gửi muộn”."),
]
# Giá trị mặc định khi bộ quy tắc của khoa chưa có mục đó (giả định của nhóm, chỉnh được trên màn hình)
PARAM_DEFAULTS = {"leave_policy.annual_days": ANNUAL_LEAVE_DAYS, "leave_policy.seniority_step_years": 5,
                  "leave_policy.seniority_repeat": True, "leave_policy.deadline_day": LEAVE_DEADLINE_DAY,
                  "ot_ledger.max_payback_hours": 16, "ot_ledger.deadline_month": 3}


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
    """Phần khoa tự đặt đè lên bộ quy tắc gốc (chuỗi JSON, rỗng = không có): điều kiện khoa chỉnh,
    ngày lễ khoa nhập (hours_target.holidays) và ngày sự kiện cần thêm người (events)."""
    r = store.row("SELECT data FROM dept_rule WHERE dept=?", dept_id)
    over = json.loads(r["data"]) if r and r["data"] not in ("", "{}") else {}
    hol = [x["day"] for x in store.rows("SELECT day FROM dept_holiday WHERE dept=? ORDER BY day", dept_id)]
    if hol:
        base = svc.ruleset(dept_ruleset_path(dept_id)).data["hours_target"].get("holidays") or []
        over.setdefault("hours_target", {})["holidays"] = sorted(set(base) | set(hol))
    ev = store.rows("SELECT * FROM event_day WHERE dept=? ORDER BY day", dept_id)
    if ev:
        over["events"] = {e["day"]: {"D": e["d_need"], "N": e["n_need"], "note": e["note"] or ""} for e in ev}
    return json.dumps(over, ensure_ascii=False, sort_keys=True) if over else ""


def dept_rules(dept_id: str):
    """Bộ quy tắc khoa đang dùng thật: file gốc cộng điều kiện khoa tự chỉnh, ngày lễ, ngày sự kiện."""
    return svc.ruleset(dept_ruleset_path(dept_id), _ov_json(dept_id))


def _param_value(data: dict, path: str, typ):
    v = _get_path(data, path)
    if v is None:
        v = PARAM_DEFAULTS.get(path, 0 if typ is int else False)
    return int(v or 0) if typ is int else bool(v)


def param(dept_id: str, path: str):
    """Giá trị đang dùng của một điều kiện trong RULE_PARAMS (có giá trị mặc định khi bộ quy tắc chưa có)."""
    typ = next(t for _, p, _, t, *_ in RULE_PARAMS if p == path)
    return _param_value(dept_rules(dept_id).data, path, typ)


def rule_params(dept_id: str) -> list[dict]:
    """Các điều kiện chỉnh được: giá trị gốc (theo bộ quy tắc), giá trị đang dùng, đã chỉnh chưa."""
    base = svc.ruleset(dept_ruleset_path(dept_id)).data
    cur = dept_rules(dept_id).data
    out = []
    for group, path, label, typ, lo, hi, help_ in RULE_PARAMS:
        b, c = _param_value(base, path, typ), _param_value(cur, path, typ)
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
    """Quản trị đặt lại mật khẩu (ngẫu nhiên, hiện một lần). Người đó bị đăng xuất khỏi mọi nơi."""
    _need_admin(actor)
    pw = random_password()
    with store.transaction():
        _set_password(username, pw)
        revoke_sessions(username)
    return pw


def unlock_account(actor: str, username: str) -> None:
    _need_admin(actor)
    store.run("UPDATE account SET locked=0, fails=0, locked_at=NULL WHERE username=?", username)


def set_active(actor: str, username: str, active: bool) -> None:
    _need_admin(actor)
    if username == actor:
        raise UserError("Không tắt được chính tài khoản đang dùng.")
    with store.transaction():
        store.run("UPDATE account SET active=? WHERE username=?", int(active), username)
        if not active:
            revoke_sessions(username)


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
    saved_at: str | None = None      # lần lưu gần nhất (Nháp, điều chỉnh sau chốt)
    saved_by: str | None = None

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


_PERIOD_COLS = "id, dept, start, end, status, locked_by, locked_at, name, version, solve_sec, saved_at, saved_by"


def _period(r: dict) -> Period:
    return Period(r["id"], r["dept"], date.fromisoformat(r["start"]), date.fromisoformat(r["end"]), r["status"],
                  r["locked_by"], r["locked_at"], r["name"], r["version"], r["solve_sec"], r["saved_at"],
                  r["saved_by"])


def periods(dept_id: str) -> list[Period]:
    """Mới nhất trước."""
    return [_period(r) for r in store.rows(
        f"SELECT {_PERIOD_COLS} FROM period WHERE dept=? ORDER BY start DESC", dept_id)]


def period(pid: int) -> Period | None:
    r = store.row(f"SELECT {_PERIOD_COLS} FROM period WHERE id=?", pid)
    return _period(r) if r else None


def _period_or_fail(pid: int) -> Period:
    p = period(pid)
    if p is None:
        raise UserError("Không tìm thấy kỳ lịch này. Tải lại trang.")
    return p


def period_of_day(dept_id: str, d: date) -> Period | None:
    return next((p for p in periods(dept_id) if p.has(d)), None)


def locked_periods(dept_id: str) -> list[Period]:
    """Cũ trước."""
    return sorted((p for p in periods(dept_id) if p.locked), key=lambda p: p.start)


def default_view_period(dept_id: str) -> Period | None:
    """Kỳ đã chốt chứa hôm nay, nếu không có thì kỳ đã chốt sắp tới, cuối cùng là kỳ mới nhất."""
    lp, t = locked_periods(dept_id), today()
    return next((p for p in lp if p.has(t)), None) or next((p for p in lp if p.start > t), None) or (lp[-1] if lp else None)


@lru_cache(maxsize=64)
def _base_doc(pid: int, digest: str, source: bytes, name: str, rs_path: str, ov: str) -> svc.RosterDoc:
    return svc.open_roster(name, source, ruleset_path=rs_path, overrides=ov)


def load_doc(pid: int) -> svc.RosterDoc:
    r = store.row("SELECT * FROM period WHERE id=?", pid)
    if r is None:
        raise UserError("Không tìm thấy kỳ lịch này. Tải lại trang.")
    base = _base_doc(pid, hashlib.sha1(r["source"]).hexdigest(), r["source"], r["name"], dept_ruleset_path(r["dept"]),
                     _ov_json(r["dept"]))
    grid = store.grid_from_json(r["grid"])
    called = {c for c in store.cells_from_json(r["called_in"] or "[]") if grid.get(c) == "N"}
    return replace(base, grid=grid, pinned=store.cells_from_json(r["pinned"]),
                   blocked=store.cells_from_json(r["blocked"]), fills=store.grid_from_json(r["fills"]),
                   version=r["version"], origin=r["origin"] or "file", note=r["note"] or "", called_in=called)


def adjusted(pid: int) -> set[tuple[str, int]]:
    r = store.row("SELECT adjusted FROM period WHERE id=?", pid)
    return store.cells_from_json(r["adjusted"]) if r else set()


def _check_version(pid: int, base_version: str | None, after_lock: bool = False) -> None:
    """Người dùng đang xem bản `base_version`; nếu kỳ đã được lưu bản khác (người khác vừa sửa) thì báo Conflict."""
    if base_version is None:
        return
    r = store.row("SELECT version, saved_at, saved_by FROM period WHERE id=?", pid)
    if r is None or r["version"] == base_version:
        return
    who = r["saved_by"] or "người khác"
    at = f" lúc {r['saved_at'][11:16]}" if r["saved_at"] else ""
    if after_lock:
        raise Conflict(f"Lịch vừa được {who} đổi{at}. Màn hình đã tải bản mới; xem lại phần xem trước rồi áp dụng lại.")
    raise Conflict(f"Kỳ này vừa được {who} lưu{at}. Bảng đã tải bản mới; các ô bạn đang sửa vẫn được giữ, "
                   f"xem lại rồi bấm Lưu nháp.")


def _write_doc(pid: int, doc: svc.RosterDoc, adjusted_cells: set | None = None, solve_sec: float | None = None,
               by: str | None = None) -> str:
    version = uuid.uuid4().hex[:12]
    called = {c for c in doc.called_in if doc.grid.get(c) == "N"}
    sets = ["grid=?", "pinned=?", "blocked=?", "fills=?", "version=?", "called_in=?", "saved_at=?", "saved_by=?"]
    args: list = [store.grid_to_json(doc.grid), store.cells_to_json(doc.pinned), store.cells_to_json(doc.blocked),
                  store.grid_to_json(doc.fills), version, store.cells_to_json(called), store.now(),
                  display(by) if by else None]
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


def _log_note(pid: int, actor: str, staff: str, day: date, reason: str) -> None:
    """Một dòng nhật ký không gắn với ô lịch (đổi danh sách nhân sự, mở lại chốt...)."""
    store.run("INSERT INTO edit_log (period, at, by, staff, day, before, after, reason) VALUES (?,?,?,?,?,?,?,?)",
              pid, store.now(), display(actor), staff, day.isoformat(), "", "", reason)


def edit_log(pid: int) -> list[dict]:
    return store.rows("SELECT * FROM edit_log WHERE period=? ORDER BY id DESC", pid)


def diff_grid(old: dict, new: dict) -> list[tuple[str, int, str | None, str | None]]:
    keys = set(old) | set(new)
    return sorted((s, i, old.get((s, i)), new.get((s, i))) for s, i in keys if old.get((s, i)) != new.get((s, i)))


def _insert_period(dept_id: str, doc: svc.RosterDoc, status: str = "draft", solve_sec: float | None = None,
                   locked_by: str | None = None) -> int:
    days = doc.days
    with store.transaction():                       # kiểm tra trùng ngày và thêm kỳ trong cùng một giao dịch
        clash = next((p for p in periods(dept_id) if not (days[-1] < p.start or days[0] > p.end)), None)
        if clash:
            raise UserError(f"Trùng ngày với {clash.label} ({clash.range}). Chọn khoảng ngày khác.")
        return store.run(
            "INSERT INTO period (dept, start, end, status, locked_by, locked_at, name, source, grid, pinned, blocked, "
            "fills, origin, note, solve_sec, version, called_in) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            dept_id, days[0].isoformat(), days[-1].isoformat(), status, locked_by,
            store.now() if locked_by else None, doc.name, doc.source, store.grid_to_json(doc.grid),
            store.cells_to_json(doc.pinned), store.cells_to_json(doc.blocked), store.grid_to_json(doc.fills),
            doc.origin, doc.note, solve_sec, uuid.uuid4().hex[:12], store.cells_to_json(doc.called_in))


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
    days = [start + timedelta(days=k) for k in range(n)]
    data = svc._wb_bytes(gen.build(start, n, {}, dept=gen.dept_title(dept(dept_id)["label"]),
                                   names=staff_names(dept_id), holidays=svc.holidays_in(dept_rules(dept_id), days)))
    doc = svc.open_roster(f"Lich_truc_{start:%d%m%Y}_{end:%d%m%Y}.xlsx", data, origin="thang_moi",
                          note="Kỳ tạo từ nhân sự giả lập.", ruleset_path=dept_ruleset_path(dept_id),
                          overrides=_ov_json(dept_id))
    return _insert_period(dept_id, doc)


def save_draft(actor: str, pid: int, new_doc: svc.RosterDoc, reason: str = "", solve_sec: float | None = None,
               base_version: str | None = None) -> int:
    """Lưu lịch Nháp; trả về số ô đã đổi.
    base_version: bản lịch người dùng đang sửa; người khác đã lưu bản mới hơn thì báo Conflict, không ghi đè."""
    with store.transaction():
        p = _period_or_fail(pid)
        _need(actor, p.dept, XEP)
        if p.locked:
            raise UserError("Kỳ này đã chốt. Sửa ở trang “Điều chỉnh sau chốt”, hoặc mở lại chốt trước.")
        _check_version(pid, base_version)
        old = load_doc(pid)
        ch = diff_grid(old.grid, new_doc.grid)
        _write_doc(pid, new_doc, solve_sec=solve_sec, by=actor)
        _log(pid, actor, p, ch, reason)
        return len(ch)


def save_solve_time(pid: int, sec: float) -> None:
    store.run("UPDATE period SET solve_sec=? WHERE id=?", sec, pid)


def lock(actor: str, pid: int, confirm_errors: bool = False, base_version: str | None = None) -> None:
    with store.transaction():
        p = _period_or_fail(pid)
        _need(actor, p.dept, XEP)
        if p.locked:
            raise UserError(f"{p.label} đã được {p.locked_by or 'người khác'} chốt lúc {p.locked_at or '–'}. Tải lại trang.")
        _check_version(pid, base_version)
        errs = errors(load_doc(pid))
        if errs and not confirm_errors:
            raise NeedConfirm(errs)
        store.run("UPDATE period SET status='locked', locked_by=?, locked_at=? WHERE id=?",
                  display(actor), store.now(), pid)


def unlock(actor: str, pid: int, reason: str) -> None:
    with store.transaction():
        p = _period_or_fail(pid)
        _need(actor, p.dept, XEP)
        if not reason.strip():
            raise UserError("Nhập lý do mở lại chốt rồi bấm lại.")
        if not p.locked:
            raise UserError(f"{p.label} đang là Nháp, không cần mở lại chốt.")
        store.run("UPDATE period SET status='draft' WHERE id=?", pid)
        _log_note(pid, actor, "–", p.start, "Mở lại chốt: " + reason.strip())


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


def apply_after_lock(actor: str, pid: int, changes: list[Change], reason: str, confirm: bool = False,
                     base_version: str | None = None) -> list[str]:
    """Áp dụng thay đổi vào kỳ đã chốt (không mở lại chốt). Trả về danh sách người được báo.
    base_version: bản lịch người dùng xem lúc xem trước; người khác vừa đổi lịch thì báo Conflict."""
    with store.transaction():
        p = _period_or_fail(pid)
        _need(actor, p.dept, XEP)
        if not p.locked:
            raise UserError("Kỳ này chưa chốt. Sửa trực tiếp ở trang “Xếp / sửa lịch”.")
        if not changes:
            raise UserError("Không có ô nào thay đổi.")
        _need_future(p, changes)
        _check_version(pid, base_version, after_lock=True)
        doc = load_doc(pid)
        changes = [(s, i, doc.grid.get((s, i)), a) for s, i, _, a in changes]      # lấy “trước” mới nhất
        ne = new_errors(doc, changes)
        if ne and not confirm:
            raise NeedConfirm(ne)
        adj = adjusted(pid) | {(s, i) for s, i, _, _ in changes}
        _write_doc(pid, apply_changes(doc, changes), adjusted_cells=adj, by=actor)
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


def fill_vacancy(actor: str, vid: int, staff: str, confirm: bool = False, base_version: str | None = None) -> list[str]:
    with store.transaction():
        v = store.row("SELECT * FROM vacancy WHERE id=?", vid)
        if not v or v["filled"]:
            raise UserError("Ca này đã có người thay. Tải lại trang.")
        p = _period_or_fail(v["period"])
        doc = load_doc(p.id)
        who = apply_after_lock(actor, p.id, [(staff, v["day"], doc.grid.get((staff, v["day"])), v["shift"])],
                               f"Điền ca trống do {v['left_staff']} nghỉ", confirm, base_version=base_version)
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


def leave_deadline(d: date, dept_id: str | None = None) -> date:
    """Hạn gửi đơn nghỉ cho ngày d: ngày `deadline_day` (mặc định 10) của tháng chứa ngày bắt đầu kỳ."""
    start = period_containing(d)[0]
    day = param(dept_id, "leave_policy.deadline_day") if dept_id else LEAVE_DEADLINE_DAY
    return start.replace(day=max(1, min(28, int(day))))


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
    with store.transaction():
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
        late = today() > leave_deadline(start, dept_id)
        store.run("INSERT INTO leave_req (dept, staff, start, end, code, reason, created, status, late) "
                  "VALUES (?,?,?,?,?,?,?,?,?)", dept_id, staff, start.isoformat(), end.isoformat(), code,
                  reason.strip(), today().isoformat(), "pending", int(late))
        return late


def withdraw_leave(actor: str, lid: int) -> None:
    with store.transaction():
        r = store.row("SELECT * FROM leave_req WHERE id=?", lid)
        if r is None:
            raise UserError("Không tìm thấy yêu cầu này. Tải lại trang.")
        _need_staff(actor, r["dept"], r["staff"])
        if r["status"] != "pending":
            raise UserError("Yêu cầu đã được xử lý, không rút được nữa.")
        store.run("UPDATE leave_req SET status='withdrawn' WHERE id=?", lid)


# ---------- Ngày phép năm ----------

def staff_profile(dept_id: str, staff: str) -> dict | None:
    return store.row("SELECT * FROM staff_profile WHERE dept=? AND staff=?", dept_id, staff)


def set_start_year(actor: str, dept_id: str, staff: str, year: int | None) -> None:
    """Năm vào làm của một người (dùng để cộng phép theo thâm niên). None = chưa biết."""
    _need(actor, dept_id, XEP)
    if year is not None and not 1960 <= int(year) <= today().year:
        raise UserError(f"Năm vào làm phải từ 1960 đến {today().year}.")
    store.run("INSERT INTO staff_profile (dept, staff, start_year) VALUES (?,?,?) ON CONFLICT (dept, staff) "
              "DO UPDATE SET start_year=excluded.start_year", dept_id, staff, None if year is None else int(year))


def annual_entitlement(dept_id: str, staff: str, year: int) -> tuple[int, str]:
    """(số ngày phép năm `year`, giải thích). Phép cơ bản cộng thâm niên theo năm vào làm (giả định, chỉnh được)."""
    base = param(dept_id, "leave_policy.annual_days")
    step = param(dept_id, "leave_policy.seniority_step_years")
    prof = staff_profile(dept_id, staff)
    if not step:
        return base, f"{base} ngày, không cộng thâm niên"
    if not prof or prof["start_year"] is None:
        return base, f"{base} ngày cơ bản (chưa nhập năm vào làm nên chưa cộng thâm niên)"
    years = max(0, year - int(prof["start_year"]))
    bonus = years // step if param(dept_id, "leave_policy.seniority_repeat") else int(years >= step)
    return base + bonus, f"{base} ngày cơ bản + {bonus} ngày thâm niên ({years} năm làm việc)"


def annual_leave_days(dept_id: str, staff: str, year: int) -> set[date]:
    """Các ngày phép (P) trong năm `year`: ô P trên lịch (mọi kỳ, Nháp và đã chốt), cộng ngày của đơn P đã duyệt
    nhưng chưa có kỳ lịch chứa ngày đó."""
    ps = periods(dept_id)
    out: set[date] = set()
    for p in ps:
        if p.end.year < year or p.start.year > year:
            continue
        doc = load_doc(p.id)
        out |= {p.day(i) for i in range(p.n) if p.day(i).year == year and doc.grid.get((staff, i)) == "P"}
    for r in leaves(dept_id, staff, "approved"):
        if r["code"] != "P":
            continue
        for k in range((r["end_d"] - r["start_d"]).days + 1):
            d = r["start_d"] + timedelta(days=k)
            if d.year == year and not any(p.has(d) for p in ps):
                out.add(d)
    return out


def annual_leave_used(dept_id: str, staff: str, year: int) -> int:
    return len(annual_leave_days(dept_id, staff, year))


def leave_balance(dept_id: str, staff: str, year: int | None = None) -> dict:
    """Phép năm của một người: được nghỉ, đã dùng / đã xếp, đang chờ duyệt, còn lại."""
    year = year or today().year
    total, why = annual_entitlement(dept_id, staff, year)
    used = annual_leave_days(dept_id, staff, year)
    pending = set()
    for r in leaves(dept_id, staff, "pending"):
        if r["code"] == "P":
            pending |= {r["start_d"] + timedelta(days=k) for k in range((r["end_d"] - r["start_d"]).days + 1)
                        if (r["start_d"] + timedelta(days=k)).year == year}
    pending -= used
    return {"year": year, "total": total, "why": why, "used": len(used), "pending": len(pending),
            "left": total - len(used)}


def leave_warnings(r: dict) -> list[str]:
    p = period_of_day(r["dept"], r["start_d"])
    out: list[str] = []
    if p is not None:
        doc = load_doc(p.id)
        rs = svc.rs(doc)
        problem, _ = svc.check(doc)
        grid = dict(doc.grid)
        for k in range((r["end_d"] - r["start_d"]).days + 1):
            d = r["start_d"] + timedelta(days=k)
            if not p.has(d):
                continue
            i = p.idx(d)
            c = grid.get((r["staff"], i))
            if c in ("D", "N") and (r["staff"], i) not in doc.called_in:
                need = problem.need(c, i)
                left = sum(1 for (s, j), v in grid.items() if j == i and v == c and (s, j) not in doc.called_in) - 1
                if left < need:
                    out.append(f"**{ddmm(d)} thiếu người:** ca {c} còn {left}/{need} nếu duyệt. "
                               "Cần chọn người thay sau khi duyệt.")
            grid[(r["staff"], i)] = r["code"]
        info = staff_info(doc).get(r["staff"])
        if info is not None and info.kind == INPATIENT:
            h = sum(rs.hours_of(grid.get((r["staff"], i))) for i in range(p.n))
            lo, _ = problem.hours_range()
            if h < lo:
                hard = " Khoa đang bật giờ tối thiểu bắt buộc, lịch sẽ báo lỗi V11." if problem.min_hours_hard() else ""
                out.append(f"**Thiếu giờ:** {r['staff']} còn {h}h sau khi nghỉ (dưới {lo}h).{hard}")
            if problem.min_week_hours_hard():
                # Chỉ báo các tuần trọn có ngày nghỉ này rơi vào
                wlo, _ = problem.week_hours_range()
                touched = {p.idx(r["start_d"] + timedelta(days=k)) for k in range((r["end_d"] - r["start_d"]).days + 1)
                           if p.has(r["start_d"] + timedelta(days=k))}
                for days in problem.full_weeks():
                    if not touched & set(days):
                        continue
                    wh = sum(rs.hours_of(grid.get((r["staff"], i))) for i in days)
                    if wh < wlo:
                        out.append(f"**Thiếu giờ tuần:** {r['staff']} tuần {ddmm(p.day(days[0]))} – "
                                   f"{ddmm(p.day(days[-1]))} còn {wh}h sau khi nghỉ (dưới {wlo}h). Khoa đang bật giờ "
                                   "tối thiểu mỗi tuần bắt buộc, lịch sẽ báo lỗi V12.")
    if r["code"] == "P":
        year = r["start_d"].year
        used = annual_leave_days(r["dept"], r["staff"], year)
        req = {r["start_d"] + timedelta(days=k) for k in range((r["end_d"] - r["start_d"]).days + 1)}
        new = {d for d in req if d.year == year} - used
        total, _ = annual_entitlement(r["dept"], r["staff"], year)
        if len(used) + len(new) > total:
            out.append(f"**Vượt phép năm:** {r['staff']} đã dùng hoặc đã xếp {len(used)} ngày phép năm {year}, "
                       f"duyệt thêm {len(new)} ngày thành {len(used) + len(new)}/{total} ngày.")
    return out


def decide_leave(actor: str, lid: int, approve: bool, note: str = "") -> str:
    with store.transaction():
        r = store.row("SELECT * FROM leave_req WHERE id=?", lid)
        if r is None:
            raise UserError("Không tìm thấy yêu cầu này. Tải lại trang.")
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
            _write_doc(p.id, apply_changes(doc, ch), by=actor)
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
                + (f"{len(vac)} ca bị trống, chọn người thay ở “Điều chỉnh sau chốt” → “Nghỉ đã duyệt chưa điền”."
                   if vac else ""))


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
    with store.transaction():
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
    with store.transaction():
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
    with store.transaction():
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


def _swap_or_fail(sid: int) -> dict:
    r = store.row("SELECT * FROM swap_req WHERE id=?", sid)
    if r is None:
        raise UserError("Không tìm thấy yêu cầu này. Tải lại trang.")
    r["give_d"] = date.fromisoformat(r["give_day"])
    r["take_d"] = date.fromisoformat(r["take_day"]) if r["take_day"] else None
    return r


def withdraw_swap(actor: str, sid: int) -> None:
    with store.transaction():
        r = _swap_or_fail(sid)
        _need_staff(actor, r["dept"], r["from_staff"])
        if r["status"] not in ("wait_peer", "wait_mgr"):
            raise UserError("Yêu cầu đã được xử lý, không rút được nữa.")
        store.run("UPDATE swap_req SET status='withdrawn' WHERE id=?", sid)


def answer_swap(actor: str, sid: int, ok: bool) -> None:
    with store.transaction():
        r = _swap_or_fail(sid)
        _need_staff(actor, r["dept"], r["to_staff"])
        if r["status"] != "wait_peer":
            raise UserError("Yêu cầu này đã được trả lời hoặc đã rút.")
        if ok:
            store.run("UPDATE swap_req SET status='wait_mgr' WHERE id=?", sid)
        else:
            store.run("UPDATE swap_req SET status='rejected', decided_by=?, decided_at=? WHERE id=?",
                      display(actor), store.now(), sid)
            notify(r["dept"], r["from_staff"], f"{r['to_staff']} không nhận ca {ddmm(r['give_d'])}. "
                                               "Chọn đồng nghiệp khác hoặc rút yêu cầu.")


def decide_swap(actor: str, sid: int, approve: bool, note: str = "", confirm: bool = False,
                base_version: str | None = None) -> str:
    with store.transaction():
        r = _swap_or_fail(sid)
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
        p = _period_or_fail(r["period"])
        ch = swap_changes(load_doc(p.id), p, r)
        who = apply_after_lock(actor, p.id, ch, f"Duyệt {kind} ca" + (f": {note.strip()}" if note.strip() else ""),
                               confirm, base_version=base_version)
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


@dataclass
class LedgerRow:
    """Một dòng của sổ giờ thừa (ghi nợ): một người trong một kỳ."""
    period: Period
    hours: int            # giờ tính của kỳ theo mã ca (ca làm và ngày nghỉ có tính giờ như P, NB)
    nb: int               # giờ nghỉ bù (NB) dùng trong kỳ: trừ vào số dư
    quota: int            # định mức của kỳ
    delta: int            # thừa (+) / thiếu (−) của kỳ = hours − nb − quota
    adjust: int           # điều chỉnh tay trong kỳ (trả tiền, xóa nợ…)
    start: int            # số dư đầu kỳ
    end: int              # số dư cuối kỳ = start + delta + adjust
    projected: bool       # kỳ còn Nháp: con số dự kiến
    overdue: int = 0      # giờ thừa năm trước còn lại sau hạn nghỉ bù, tính đến cuối kỳ (giả định)
    overdue_year: int | None = None


def _fifo(st: dict, change: int, year: int) -> None:
    """Cộng giờ thừa vào quỹ của năm `year`; giờ thiếu trừ vào giờ thừa cũ nhất trước (vào trước, ra trước)."""
    if change > 0:
        pay = min(st["neg"], change)
        st["neg"] -= pay
        change -= pay
        if change:
            b = st["buckets"]
            if b and b[-1][0] == year:
                b[-1][1] += change
            else:
                b.append([year, change])
    elif change < 0:
        need = -change
        b = st["buckets"]
        while need and b:
            take = min(need, b[0][1])
            b[0][1] -= take
            need -= take
            if not b[0][1]:
                b.pop(0)
        st["neg"] += need


def _overdue(st: dict, year: int, month: int, deadline_month: int) -> tuple[int | None, int]:
    """(năm cũ nhất quá hạn, tổng giờ quá hạn) của quỹ giờ thừa sau kỳ tháng `month`/`year`."""
    late = [(y, h) for y, h in st["buckets"] if year > y + 1 or (year == y + 1 and month > deadline_month)]
    return (late[0][0] if late else None), sum(h for _, h in late)


def _ledger_rows(dept_id: str, items: list[tuple[Period, svc.RosterDoc]]) -> dict[str, list[LedgerRow]]:
    opening = {r["staff"]: int(r["hours"]) for r in store.rows("SELECT staff, hours FROM ot_opening WHERE dept=?", dept_id)}
    adj: dict[tuple[str, int], int] = {}
    for r in store.rows("SELECT staff, period, hours FROM ot_adjust WHERE dept=?", dept_id):
        adj[(r["staff"], r["period"])] = adj.get((r["staff"], r["period"]), 0) + int(r["hours"])
    deadline = param(dept_id, "ot_ledger.deadline_month")
    out: dict[str, list[LedgerRow]] = {}
    state: dict[str, dict] = {}
    for p, doc in items:
        problem, _ = svc.check(doc)
        rules = svc.rs(doc)
        quota = problem.monthly_quota()
        year, month = p.end.year, p.end.month
        for s in problem.staff:
            if s.kind != INPATIENT:
                continue
            h = hours(doc, s.code)
            nb = sum(rules.hours_of("NB") for i in range(p.n) if doc.grid.get((s.code, i)) == "NB")
            delta = h - nb - quota
            a = adj.get((s.code, p.id), 0)
            if s.code not in state:
                o = opening.get(s.code, 0)
                state[s.code] = {"neg": max(0, -o), "buckets": [[year, o]] if o > 0 else []}
            prev = out.get(s.code)
            start = prev[-1].end if prev else opening.get(s.code, 0)
            _fifo(state[s.code], delta + a, year)
            od_year, od = _overdue(state[s.code], year, month, deadline)
            out.setdefault(s.code, []).append(LedgerRow(p, h, nb, quota, delta, a, start, start + delta + a,
                                                        not p.locked, od, od_year))
    return out


def overtime(dept_id: str, include_drafts: bool = False) -> tuple[list[Period], dict[str, list[LedgerRow]]]:
    """Sổ giờ thừa theo các kỳ đã chốt (cũ trước); include_drafts: tính cả kỳ Nháp (dự kiến).
    Thừa / thiếu của kỳ = giờ tính − giờ nghỉ bù (NB) − định mức; số dư cuối kỳ = số dư đầu kỳ + thừa / thiếu
    + điều chỉnh tay. Số dư đầu tiên do người xếp lịch nhập (mặc định 0). Khoa chưa xác nhận cách tính."""
    ps = sorted((p for p in periods(dept_id) if p.locked or include_drafts), key=lambda p: p.start)
    return ps, _ledger_rows(dept_id, [(p, load_doc(p.id)) for p in ps])


def balances_before(dept_id: str, start: date) -> dict[str, int]:
    """Số dư giờ thừa của từng người trước ngày `start` (theo các kỳ đã chốt kết thúc trước ngày đó)."""
    ps = [p for p in locked_periods(dept_id) if p.end < start]
    rows = _ledger_rows(dept_id, [(p, load_doc(p.id)) for p in ps])
    opening = {r["staff"]: int(r["hours"]) for r in store.rows("SELECT staff, hours FROM ot_opening WHERE dept=?", dept_id)}
    return {**opening, **{s: v[-1].end for s, v in rows.items()}}


def payback_targets(p: Period, doc: svc.RosterDoc | None = None) -> dict[str, int]:
    """Mục tiêu giờ riêng cho máy xếp khi khoa bật "ưu tiên nghỉ bù": người còn giờ thừa được đặt mục tiêu thấp hơn
    định mức (tối đa max_payback_hours), nhưng không dưới giờ tối thiểu mỗi kỳ. Không bật thì trả về rỗng."""
    if not param(p.dept, "ot_ledger.solver_uses_balance"):
        return {}
    doc = doc or load_doc(p.id)
    problem, _ = svc.check(doc)
    quota = problem.monthly_quota()
    lo, _ = problem.hours_range()
    cap = param(p.dept, "ot_ledger.max_payback_hours")
    out = {}
    for s, bal in balances_before(p.dept, p.start).items():
        if bal > 0 and any(x.code == s and x.kind == INPATIENT for x in problem.staff):
            t = max(lo, quota - min(bal, cap))
            if t < quota:
                out[s] = t
    return out


def ledger_sheet(pid: int, doc: svc.RosterDoc | None = None) -> dict:
    """Nội dung sheet Ghi_no khi xuất Excel một kỳ: số dư đầu kỳ (từ các kỳ đã chốt trước), giờ của kỳ này, số dư cuối."""
    p = _period_or_fail(pid)
    doc = doc or load_doc(pid)
    items = [(x, load_doc(x.id)) for x in locked_periods(p.dept) if x.end < p.start] + [(p, doc)]
    rows = _ledger_rows(p.dept, items)
    out = []
    for s, v in sorted(rows.items(), key=lambda kv: _staff_order(doc).get(kv[0], 999)):
        r = v[-1]
        if r.period.id != pid:
            continue
        note = []
        if r.projected:
            note.append("dự kiến (kỳ Nháp)")
        if r.overdue:
            note.append(f"{r.overdue}h giờ thừa năm {r.overdue_year} quá hạn nghỉ bù")
        out.append({"staff": s, "start": r.start, "hours": r.hours, "nb": r.nb, "quota": r.quota, "delta": r.delta,
                    "adjust": r.adjust, "end": r.end, "note": "; ".join(note)})
    return {"title": f"SỔ GHI NỢ GIỜ · {p.label} ({p.range})",
            "notes": ["Thừa (+) / thiếu (−) của kỳ = giờ tính − giờ nghỉ bù (NB) − định mức. "
                      "Số dư cuối kỳ = số dư đầu kỳ + thừa / thiếu + điều chỉnh tay. Dương: được nghỉ bù; âm: còn nợ giờ.",
                      "Cách tính và hạn nghỉ bù là giả định của nhóm, khoa chưa xác nhận. Dữ liệu giả lập."],
            "rows": out}


def _staff_order(doc: svc.RosterDoc) -> dict[str, int]:
    return {r.code: i for i, r in enumerate(doc.raw.rows)}


def set_opening(actor: str, dept_id: str, staff: str, hours_: int, note: str = "") -> None:
    """Số dư giờ thừa đầu tiên (trước kỳ đã chốt đầu tiên) của một người. 0 = xóa."""
    _need(actor, dept_id, XEP)
    try:
        h = int(hours_)
    except (TypeError, ValueError):
        raise UserError("Số giờ phải là số nguyên (âm nếu còn nợ giờ).") from None
    if not -400 <= h <= 400:
        raise UserError("Số dư đầu phải từ −400 đến 400 giờ.")
    if h == 0:
        store.run("DELETE FROM ot_opening WHERE dept=? AND staff=?", dept_id, staff)
        return
    store.run("INSERT INTO ot_opening (dept, staff, hours, note, updated, by) VALUES (?,?,?,?,?,?) "
              "ON CONFLICT (dept, staff) DO UPDATE SET hours=excluded.hours, note=excluded.note, "
              "updated=excluded.updated, by=excluded.by", dept_id, staff, h, note.strip(), store.now(), display(actor))


def openings(dept_id: str) -> list[dict]:
    return store.rows("SELECT * FROM ot_opening WHERE dept=? ORDER BY staff", dept_id)


def add_adjustment(actor: str, pid: int, staff: str, hours_: int, reason: str) -> int:
    """Điều chỉnh tay số dư giờ thừa ở cuối một kỳ đã chốt (ví dụ quy ra tiền, xóa nợ quá hạn). Bắt buộc ghi lý do."""
    p = _period_or_fail(pid)
    _need(actor, p.dept, XEP)
    if not p.locked:
        raise UserError("Chỉ điều chỉnh số dư ở kỳ đã chốt.")
    try:
        h = int(hours_)
    except (TypeError, ValueError):
        raise UserError("Số giờ phải là số nguyên (âm để trừ, dương để cộng).") from None
    if h == 0 or not -400 <= h <= 400:
        raise UserError("Số giờ điều chỉnh phải khác 0, từ −400 đến 400.")
    if not reason.strip():
        raise UserError("Ghi lý do điều chỉnh (ví dụ “Quy ra tiền theo quyết định …”).")
    return store.run("INSERT INTO ot_adjust (dept, staff, period, hours, reason, at, by) VALUES (?,?,?,?,?,?,?)",
                     p.dept, staff, pid, h, reason.strip(), store.now(), display(actor))


def adjustments(dept_id: str) -> list[dict]:
    return store.rows("SELECT * FROM ot_adjust WHERE dept=? ORDER BY id DESC", dept_id)


def remove_adjustment(actor: str, aid: int) -> None:
    r = store.row("SELECT * FROM ot_adjust WHERE id=?", aid)
    if r is None:
        raise UserError("Không tìm thấy điều chỉnh này. Tải lại trang.")
    _need(actor, r["dept"], XEP)
    store.run("DELETE FROM ot_adjust WHERE id=?", aid)


# ============================== Danh sách nhân sự ==============================

STAFF_KINDS = {"member": "Nội trú · thành viên tua", "lead": "Nội trú · đứng đầu tua (Lead)",
               "fixed": "Cố định (hành chính, phòng khám, bên ngoài)", "reserve": "Dự phòng (chỉ gọi khi thiếu người)"}


def _kind_of(rules, code: str) -> str:
    k = rules.classify(code)
    if k == INPATIENT:
        return "lead" if rules.is_lead(code) else "member"
    return "reserve" if k == RESERVE else "fixed"


def staff_rows(pid: int) -> list[dict]:
    """Danh sách nhân sự của một kỳ theo thứ tự dòng: mã, chức danh, khối, loại, tua, cọc, tài khoản, năm vào làm."""
    p = _period_or_fail(pid)
    doc = load_doc(pid)
    rules = svc.rs(doc)
    problem, _ = svc.check(doc)
    info = {s.code: s for s in problem.staff}
    acc = {a["staff"]: a["username"] for a in assignments() if a["dept"] == p.dept and a["staff"]}
    prof = {r["staff"]: r for r in store.rows("SELECT * FROM staff_profile WHERE dept=?", p.dept)}
    out = []
    for r in doc.raw.rows:
        s = info[r.code]
        kind = _kind_of(rules, r.code)
        out.append({"code": r.code, "title": r.title, "block": r.block, "kind": kind, "kind_label": STAFF_KINDS[kind],
                    "tua": s.group, "coc": s.tier, "account": acc.get(r.code, ""),
                    "start_year": (prof.get(r.code) or {}).get("start_year"),
                    "lead_sub": kind == "member" and rules.can_lead(r.code)})
    return out


def suggest_code(pid: int, kind: str) -> str:
    """Mã gợi ý cho người mới: tiền tố của những người cùng loại (NV, LeadDD, HC...) và số kế tiếp, hợp với bộ quy tắc."""
    doc = load_doc(pid)
    rules = svc.rs(doc)
    have = {r.code for r in doc.raw.rows}
    prefixes: list[str] = []
    for r in doc.raw.rows:
        m = re.match(r"^(.*?)(\d+)$", r.code)
        if m and _kind_of(rules, r.code) == kind and m.group(1) not in prefixes:
            prefixes.append(m.group(1))
    prefixes += [x for x in {"member": ["NV"], "lead": ["LeadDD"], "fixed": ["HC"], "reserve": ["OUT"]}[kind]
                 if x not in prefixes]
    for pre in prefixes:
        nums = [int(m.group(1)) for c in have if (m := re.match(rf"^{re.escape(pre)}(\d+)$", c))]
        start = max(nums, default=0) + 1
        for k in range(start, start + 50):
            code = f"{pre}{k}"
            if code not in have and _kind_of(rules, code) == kind:
                return code
    return ""


def _clean_title(title: str) -> str:
    """Chức danh ghi vào file Excel: tối đa 30 ký tự, không bắt đầu bằng = + - @ (Excel hiểu là công thức)."""
    t = " ".join((title or "").split())
    if len(t) > 30:
        raise UserError("Chức danh tối đa 30 ký tự.")
    if t[:1] in ("=", "+", "-", "@"):
        raise UserError("Chức danh không được bắt đầu bằng = + - @.")
    return t


def _staff_edit_start(actor: str, pid: int) -> tuple[Period, svc.RosterDoc]:
    p = _period_or_fail(pid)
    _need(actor, p.dept, XEP)
    if p.locked:
        raise UserError(f"{p.label} đã chốt: danh sách nhân sự chỉ sửa ở kỳ Nháp. Mở lại chốt hoặc tạo kỳ mới.")
    return p, load_doc(pid)


def _save_staff(actor: str, p: Period, doc: svc.RosterDoc, rows: list[tuple[str, str, str]], who: str, reason: str,
                base_version: str | None) -> None:
    try:
        new = svc.with_staff(doc, rows, note=f"Danh sách nhân sự sửa trên màn hình ngày {today():%d/%m/%Y}. "
                                             "Dữ liệu giả lập.")
    except InputError as e:
        raise UserError("Danh sách mới chưa dùng được: " + " ".join(e.errors[:2])) from e
    with store.transaction():
        cur = _period_or_fail(p.id)
        if cur.locked:
            raise UserError(f"{p.label} vừa được chốt. Danh sách nhân sự chỉ sửa ở kỳ Nháp.")
        _check_version(p.id, base_version or doc.version)
        store.run("UPDATE period SET source=? WHERE id=?", new.source, p.id)
        _write_doc(p.id, new, by=actor)
        _log_note(p.id, actor, who, p.start, reason)


def add_staff(actor: str, pid: int, kind: str, code: str, title: str, after: str | None = None,
              base_version: str | None = None) -> None:
    """Thêm một người vào danh sách nhân sự của kỳ Nháp, ngay sau dòng `after` (None = đầu danh sách).
    Thứ tự dòng quyết định tua và cọc: Lead mở đầu một tua; người nội trú sau Lead thuộc tua đó, lần lượt cọc 2, 3, 4."""
    p, doc = _staff_edit_start(actor, pid)
    rules = svc.rs(doc)
    if kind not in STAFF_KINDS:
        raise UserError("Chọn loại nhân sự.")
    code = (code or "").strip()
    if not CODE_RE.match(code):
        raise UserError("Mã NV 1–20 ký tự, bắt đầu bằng chữ; chỉ dùng chữ không dấu, số, dấu chấm, gạch.")
    rows = [(r.code, r.title, r.block) for r in doc.raw.rows]
    if code in {c for c, _, _ in rows}:
        raise UserError(f"Mã {code} đã có trong danh sách. Chọn mã khác.")
    if _kind_of(rules, code) != kind:
        hint = suggest_code(pid, kind)
        raise UserError(f"Theo bộ quy tắc của khoa, mã {code} là “{STAFF_KINDS[_kind_of(rules, code)]}”, "
                        f"không phải “{STAFF_KINDS[kind]}”." + (f" Ví dụ mã hợp lệ: {hint}." if hint else ""))
    codes = [c for c, _, _ in rows]
    if after is not None and after not in codes:
        raise UserError("Không tìm thấy dòng đã chọn. Tải lại trang.")
    pos = 0 if after is None else codes.index(after) + 1
    block = rows[pos - 1][2] if pos > 0 else (rows[0][2] if rows else "")
    title = _clean_title(title) or (rows[pos - 1][1] if pos > 0 and _kind_of(rules, rows[pos - 1][0]) == kind else "")
    if kind == "member" and not any(_kind_of(rules, c) == "lead" for c in codes[:pos]):
        raise UserError("Thành viên nội trú phải đứng sau một Lead (người đứng đầu tua). "
                        "Chọn vị trí sau Lead hoặc sau một thành viên của tua đó.")
    rows.insert(pos, (code, title, block))
    _save_staff(actor, p, doc, rows, code, f"Thêm {code} vào danh sách ({STAFF_KINDS[kind]}, "
                                           + (f"sau {after})" if after else "ở đầu danh sách)"), base_version)


def remove_warnings(pid: int, code: str) -> list[str]:
    """Những gì bị ảnh hưởng nếu bỏ `code` khỏi danh sách nhân sự của kỳ."""
    p = _period_or_fail(pid)
    doc = load_doc(pid)
    rules = svc.rs(doc)
    out = []
    acc = [a["username"] for a in assignments() if a["dept"] == p.dept and a["staff"] == code]
    if acc:
        out.append(f"{code} đang gắn với tài khoản {', '.join(acc)}. Tài khoản vẫn còn nhưng không thấy lịch của mình "
                   "ở kỳ này.")
    pend = [r for r in leaves(p.dept, code, "pending") if p.has(r["start_d"])]
    prefs_ = prefs(p.dept, code, p)
    if pend or prefs_:
        out.append(f"{code} có {len(pend)} yêu cầu nghỉ đang chờ và {len(prefs_)} nguyện vọng ca trong kỳ này.")
    n = sum(1 for (s, _), v in doc.grid.items() if s == code and v)
    if n:
        out.append(f"{n} ô lịch của {code} trong kỳ này sẽ bị xóa.")
    if _kind_of(rules, code) == "lead":
        out.append(f"{code} đang đứng đầu một tua: các thành viên của tua này sẽ thuộc tua phía trên, cọc của họ đổi theo.")
    return out


def remove_staff(actor: str, pid: int, code: str, base_version: str | None = None) -> None:
    p, doc = _staff_edit_start(actor, pid)
    rows = [(r.code, r.title, r.block) for r in doc.raw.rows]
    if code not in {c for c, _, _ in rows}:
        raise UserError(f"{code} không có trong danh sách. Tải lại trang.")
    _save_staff(actor, p, doc, [x for x in rows if x[0] != code], code, f"Bỏ {code} khỏi danh sách", base_version)


def move_staff(actor: str, pid: int, code: str, step: int, base_version: str | None = None) -> None:
    """Đổi chỗ `code` với dòng ngay trên (step = −1) hoặc ngay dưới (step = 1) trong cùng khối."""
    p, doc = _staff_edit_start(actor, pid)
    rows = [(r.code, r.title, r.block) for r in doc.raw.rows]
    codes = [c for c, _, _ in rows]
    if code not in codes or step not in (-1, 1):
        raise UserError("Không tìm thấy dòng đã chọn. Tải lại trang.")
    i = codes.index(code)
    j = i + step
    if not 0 <= j < len(rows) or rows[j][2] != rows[i][2]:
        raise UserError(f"{code} đã ở {'đầu' if step < 0 else 'cuối'} khối “{rows[i][2] or 'không tên'}”.")
    rows[i], rows[j] = rows[j], rows[i]
    _save_staff(actor, p, doc, rows, code, f"Chuyển {code} {'lên trên' if step < 0 else 'xuống dưới'} {rows[i][0]}",
                base_version)


def set_staff_title(actor: str, pid: int, code: str, title: str, base_version: str | None = None) -> None:
    p, doc = _staff_edit_start(actor, pid)
    title = _clean_title(title)
    rows = [(r.code, title if r.code == code else r.title, r.block) for r in doc.raw.rows]
    if code not in {r.code for r in doc.raw.rows}:
        raise UserError(f"{code} không có trong danh sách. Tải lại trang.")
    _save_staff(actor, p, doc, rows, code, f"Đổi chức danh của {code} thành “{title}”", base_version)


# ============================== Ngày lễ, ngày sự kiện ==============================

def dept_holidays(dept_id: str) -> list[dict]:
    out = store.rows("SELECT * FROM dept_holiday WHERE dept=? ORDER BY day", dept_id)
    for r in out:
        r["day_d"] = date.fromisoformat(r["day"])
    return out


def add_holiday(actor: str, dept_id: str, day: date, name: str = "") -> None:
    """Ngày lễ khoa nhập trên màn hình (thêm vào ngày lễ đọc từ cột tô tím hồng trong file).
    Ngày lễ không tính vào định mức giờ và cần tối thiểu 1 AD nội trú như Chủ nhật; áp dụng cho mọi kỳ chứa ngày đó."""
    _need(actor, dept_id, XEP)
    store.run("INSERT INTO dept_holiday (dept, day, name, updated, by) VALUES (?,?,?,?,?) ON CONFLICT (dept, day) "
              "DO UPDATE SET name=excluded.name, updated=excluded.updated, by=excluded.by",
              dept_id, day.isoformat(), name.strip(), store.now(), display(actor))


def remove_holiday(actor: str, dept_id: str, day: date) -> None:
    _need(actor, dept_id, XEP)
    store.run("DELETE FROM dept_holiday WHERE dept=? AND day=?", dept_id, day.isoformat())


def event_days(dept_id: str) -> list[dict]:
    out = store.rows("SELECT * FROM event_day WHERE dept=? ORDER BY day", dept_id)
    for r in out:
        r["day_d"] = date.fromisoformat(r["day"])
    return out


def set_event_day(actor: str, dept_id: str, day: date, d_need: int, n_need: int, note: str = "") -> None:
    """Ngày có sự kiện phát sinh (K6): tua D / N cần d_need / n_need người, không ít hơn ngày thường."""
    _need(actor, dept_id, XEP)
    cov = dept_rules(dept_id)["coverage"]
    bd, bn = int(cov["D_per_day"]), int(cov["N_per_day"])
    try:
        d_need, n_need = int(d_need), int(n_need)
    except (TypeError, ValueError):
        raise UserError("Số người phải là số nguyên.") from None
    if d_need < bd or n_need < bn:
        raise UserError(f"Ngày sự kiện cần ít nhất bằng ngày thường: {bd} người tua D, {bn} người tua N.")
    if d_need == bd and n_need == bn:
        raise UserError(f"Số người bằng ngày thường ({bd}D + {bn}N). Tăng ít nhất một tua.")
    if d_need > bd + 10 or n_need > bn + 10:
        raise UserError("Mỗi tua thêm tối đa 10 người so với ngày thường.")
    if day < today():
        raise UserError(f"Ngày {ddmm(day)} đã qua. Chọn từ hôm nay trở đi.")
    store.run("INSERT INTO event_day (dept, day, d_need, n_need, note, updated, by) VALUES (?,?,?,?,?,?,?) "
              "ON CONFLICT (dept, day) DO UPDATE SET d_need=excluded.d_need, n_need=excluded.n_need, "
              "note=excluded.note, updated=excluded.updated, by=excluded.by",
              dept_id, day.isoformat(), d_need, n_need, note.strip(), store.now(), display(actor))


def remove_event_day(actor: str, dept_id: str, day: date) -> None:
    _need(actor, dept_id, XEP)
    store.run("DELETE FROM event_day WHERE dept=? AND day=?", dept_id, day.isoformat())


def event_gaps(p: Period, doc: svc.RosterDoc) -> list[tuple[int, str, int, int]]:
    """Ngày sự kiện (từ hôm nay) của kỳ còn thiếu người: [(chỉ số ngày, tua, đang có, cần)]."""
    problem, _ = svc.check(doc)
    pool = [s.code for s in problem.staff if s.kind in (INPATIENT, RESERVE)]
    out = []
    for i in range(p.n):
        if p.day(i) < today() or not problem.event(i):
            continue
        for shift in ("D", "N"):
            have = sum(1 for c in pool if doc.grid.get((c, i)) == shift and (c, i) not in doc.called_in)
            need = problem.need(shift, i)
            if have < need:
                out.append((i, shift, have, need))
    return out


# ============================== CN bị gọi vào trực N ==============================

def call_in_options(p: Period, doc: svc.RosterDoc) -> list[tuple[int, str]]:
    """Ngày (từ đầu kỳ đến hôm nay) và người đang trực CN, chưa ghi nhận bị gọi vào: [(chỉ số ngày, mã NV)]."""
    problem, _ = svc.check(doc)
    inp = [s.code for s in problem.staff if s.kind == INPATIENT]
    return [(i, c) for i in range(p.n) if p.day(i) <= today() for c in inp if doc.grid.get((c, i)) == "CN"]


def _with_call_in(doc: svc.RosterDoc, staff: str, day: int) -> svc.RosterDoc:
    new = apply_changes(doc, [(staff, day, "CN", "N")])
    return replace(new, called_in=doc.called_in | {(staff, day)}, fills={**doc.fills, (staff, day): CN_CALL_FILL[-6:]})


def call_in_preview(doc: svc.RosterDoc, staff: str, day: int) -> list[Violation]:
    """Lỗi quy tắc bắt buộc mới nếu ghi nhận `staff` trực CN bị gọi vào làm N ngày `day` (ví dụ hôm sau đang có ca D)."""
    before = {_key(v) for v in errors(doc)}
    return [v for v in errors(_with_call_in(doc, staff, day)) if _key(v) not in before]


def record_call_in(actor: str, pid: int, staff: str, day: int, reason: str = "", confirm: bool = False,
                   base_version: str | None = None) -> list[str]:
    """Ghi nhận người trực CN bị gọi vào làm ca N (K8): ô CN thành N, tô xanh, tính giờ như ca N, người đó vẫn là
    người CN của ngày và không tính vào số người tua N. Ghi được cho ngày hôm nay hoặc đã qua của kỳ đã chốt."""
    with store.transaction():
        p = _period_or_fail(pid)
        _need(actor, p.dept, XEP)
        if not p.locked:
            raise UserError("Chỉ ghi nhận CN bị gọi vào ở kỳ đã chốt.")
        if not 0 <= day < p.n or p.day(day) > today():
            raise UserError("Chỉ ghi nhận được khi đã gọi: chọn hôm nay hoặc một ngày đã qua của kỳ.")
        _check_version(pid, base_version, after_lock=True)
        doc = load_doc(pid)
        if doc.grid.get((staff, day)) != "CN":
            raise UserError(f"{staff} không trực CN ngày {ddmm(p.day(day))}. Tải lại trang.")
        ch = [(staff, day, "CN", "N")]
        new = _with_call_in(doc, staff, day)
        ne = call_in_preview(doc, staff, day)
        if ne and not confirm:
            raise NeedConfirm(ne)
        _write_doc(pid, new, adjusted_cells=adjusted(pid) | {(staff, day)}, by=actor)
        _log(pid, actor, p, ch, "CN bị gọi vào trực N" + (f": {reason.strip()}" if reason.strip() else ""))
        notify(p.dept, staff, f"Ghi nhận: ngày {ddmm(p.day(day))} bạn trực CN và được gọi vào làm ca N "
                              f"(tính {svc.rs(doc).hours_of('N')} giờ).")
        return [staff]


def undo_call_in(actor: str, pid: int, staff: str, day: int) -> None:
    """Bỏ ghi nhận CN bị gọi vào (ghi nhầm): ô trở lại CN, bỏ màu xanh."""
    with store.transaction():
        p = _period_or_fail(pid)
        _need(actor, p.dept, XEP)
        doc = load_doc(pid)
        if (staff, day) not in doc.called_in:
            raise UserError("Ô này chưa được ghi nhận CN bị gọi vào. Tải lại trang.")
        ch = [(staff, day, "N", "CN")]
        fills = dict(doc.fills)
        if fills.get((staff, day)) == CN_CALL_FILL[-6:]:
            fills.pop((staff, day))
        new = replace(apply_changes(doc, ch), called_in=doc.called_in - {(staff, day)}, fills=fills)
        _write_doc(pid, new, adjusted_cells=adjusted(pid) | {(staff, day)}, by=actor)
        _log(pid, actor, p, ch, "Bỏ ghi nhận CN bị gọi vào")


def call_in_counts(dept_id: str, year: int | None = None) -> dict[str, int]:
    """Số lần mỗi người trực CN bị gọi vào làm N, theo các kỳ đã chốt (của năm `year` nếu có)."""
    out: dict[str, int] = {}
    for p in locked_periods(dept_id):
        if year and p.end.year != year:
            continue
        for s, _ in load_doc(p.id).called_in:
            out[s] = out.get(s, 0) + 1
    return out


# ============================== Xuất file ==============================

def export_period(pid: int, doc: svc.RosterDoc, violations: list[Violation], wall_time: float = 0.0) -> bytes:
    """File Excel của kỳ: lịch đang hiện, sheet Kiem_tra, Thong_ke và Ghi_no (sổ giờ thừa)."""
    return svc.export_doc(doc, violations, wall_time, ledger=ledger_sheet(pid, doc))


def export_period_csv(pid: int, doc: svc.RosterDoc | None = None) -> bytes:
    """Lịch của kỳ dạng bảng dài (CSV), mỗi dòng một người một ngày. Chưa phải định dạng nhập SAP."""
    p = _period_or_fail(pid)
    return svc.export_csv(doc or load_doc(pid), unit=dept(p.dept)["label"], adjusted=adjusted(pid))


# ============================== Sao lưu, khôi phục ==============================

def backup_db(actor: str) -> bytes:
    _need_admin(actor)
    return store.backup_bytes()


def auto_backups(actor: str) -> list[dict]:
    _need_admin(actor)
    return [{"name": f.name, "size": f.stat().st_size, "at": datetime.fromtimestamp(f.stat().st_mtime)}
            for f in store.backups()]


def auto_backup_bytes(actor: str, name: str) -> bytes:
    _need_admin(actor)
    f = next((x for x in store.backups() if x.name == name), None)
    if f is None:
        raise UserError("Không tìm thấy bản sao lưu này. Tải lại trang.")
    return f.read_bytes()


def restore_db(actor: str, data: bytes) -> None:
    """Thay toàn bộ dữ liệu bằng file sao lưu. Tự sao lưu dữ liệu hiện tại trước. Mọi người phải đăng nhập lại."""
    _need_admin(actor)
    errs = store.check_backup(data)
    if errs:
        raise UserError(errs[0])
    store.backup_file("truoc_khoi_phuc")
    store.restore_bytes(data)
    _base_doc.cache_clear()


def reset_demo(actor: str) -> None:
    """Xóa toàn bộ dữ liệu và tạo lại dữ liệu giả lập ban đầu. Tự sao lưu trước. Mọi người phải đăng nhập lại."""
    _need_admin(actor)
    store.backup_file("truoc_dat_lai")
    with _seed_lock, store._lock:
        store.wipe()
        _base_doc.cache_clear()
        seed_demo()


# ============================== Dữ liệu giả lập lần đầu ==============================

DEMO_PASSWORD = "demo"
DEMO_ACCOUNTS = [
    ("ddt.demo", "Điều dưỡng trưởng (giả lập)", False), ("tk.demo", "Trưởng khoa (giả lập)", False),
    ("nv3.demo", "Điều dưỡng NV3 (giả lập)", False), ("nv6.demo", "Điều dưỡng NV6 (giả lập)", False),
    ("nv9.demo", "Điều dưỡng NV9 (giả lập)", False), ("nv12.demo", "Điều dưỡng NV12 (giả lập)", False),
    ("admin.demo", "Quản trị (giả lập)", True), ("ddk.demo", "Điều dưỡng trưởng khối (giả lập)", False),
    ("bs.demo", "Bác sĩ trưởng khoa (giả lập)", False), ("bs3.demo", "Bác sĩ BS3 (giả lập)", False),
    ("ds.demo", "Dược sĩ trưởng khoa Dược (giả lập)", False),
    ("xeplich.demo", "Người xếp lịch (giả lập)", False)]
TEMPLATE_RULESET = "mau_dieu_duong_noi_tru"
# Các khoa giả lập: tên chung của khoa, không lấy từ danh sách khoa thật của bệnh viện nào.
# Chỉ Khoa Sản (lịch Điều dưỡng) có bộ quy tắc đã khảo sát; các lịch khác dùng bộ quy tắc giả lập
# (rulesets/*_gia_lap.json) hoặc bộ mẫu cho đến khi phỏng vấn xong. Thẻ khoa vẫn hiện nhãn "Quy tắc giả lập".
# Mỗi khoa lâm sàng có 2 lịch: Điều dưỡng (mã khoa) và Bác sĩ (mã khoa + "_bs"); Khoa Dược chỉ có lịch Dược sĩ.
_DEMO_KHOA = [("san", "Khoa Sản", svc.DEFAULT_RULESET_ID), ("nhi", "Khoa Nhi", "khoa_nhi_gia_lap"),
              ("noi", "Khoa Nội tổng hợp", "khoa_noi_gia_lap"), ("ngoai", "Khoa Ngoại tổng hợp", "khoa_ngoai_gia_lap"),
              ("hstc", "Khoa Hồi sức tích cực", "khoa_hstc_gia_lap"), ("capcuu", "Khoa Cấp cứu", "khoa_capcuu_gia_lap"),
              ("khambenh", "Khoa Khám bệnh", TEMPLATE_RULESET)]
DEMO_DEPTS = ([(k, name, rid) for k, name, rid in _DEMO_KHOA]
              + [(f"{k}_bs", f"{name} · Bác sĩ", "bac_si_gia_lap") for k, name, _ in _DEMO_KHOA]
              + [("duoc", "Khoa Dược", "duoc_si_gia_lap")])
# (đơn vị, khoa, chức danh) của dữ liệu giả lập
DEMO_GROUPS = ([(k, name, "DD") for k, name, _ in _DEMO_KHOA] + [(f"{k}_bs", name, "BS") for k, name, _ in _DEMO_KHOA]
               + [("duoc", "Khoa Dược", "DS")])
# Tên khoa của các bản demo trước (có chữ "(giả lập)"): đổi sang tên mới nếu quản trị chưa sửa.
_DEMO_RENAMES = {f"{n} (giả lập)": n for n in ("Khoa Nhi", "Khoa Nội tổng hợp", "Khoa Ngoại tổng hợp",
                                              "Khoa Hồi sức tích cực", "Khoa Cấp cứu", "Khoa Dược")}
_DEMO_RENAMES["Khoa Nội tổng hợp (giả lập) · Bác sĩ"] = "Khoa Nội tổng hợp · Bác sĩ"
# Giá trị các bản demo trước gán cho khoa giả lập; còn đúng giá trị này nghĩa là quản trị chưa đổi,
# nên được chuyển sang bộ giả lập riêng của khoa.
_OLD_DEMO_RULESETS = {"khoa_san_dieu_duong v2", TEMPLATE_RULESET}
DEMO_ASSIGN = [("ddt.demo", "san", XEP, "LeadDD1"), ("ddt.demo", "nhi", XEM, ""), ("ddt.demo", "duoc", XEM, ""),
               ("tk.demo", "san", XEP, ""),
               ("nv3.demo", "san", XEM, "NV3"), ("nv6.demo", "san", XEM, "NV6"), ("nv9.demo", "san", XEM, "NV9"),
               ("nv12.demo", "san", XEM, "NV12"), ("ddk.demo", "noi", XEP, ""), ("ddk.demo", "ngoai", XEP, ""),
               ("ddk.demo", "hstc", XEP, ""), ("ddk.demo", "capcuu", XEP, ""), ("ddk.demo", "khambenh", XEP, ""),
               ("tk.demo", "san_bs", XEP, ""), ("bs.demo", "san_bs", XEP, "LeadBS1"), ("bs.demo", "noi_bs", XEP, ""),
               ("bs.demo", "khambenh_bs", XEP, ""),
               ("bs3.demo", "san_bs", XEM, "BS3"), ("ds.demo", "duoc", XEP, "")]
# Tài khoản "Xếp lịch" của trang đăng nhập demo: xếp lịch được ở mọi lịch của mọi khoa giả lập
DEMO_ASSIGN += [("xeplich.demo", did, XEP, "") for did, _, _ in DEMO_GROUPS]
DEMO_SCHEDULER = "xeplich.demo"
# Nút "Nhân viên y tế" ở trang đăng nhập: (tài khoản, nhãn nút, nhóm)
DEMO_STAFF = [("nv3.demo", "NV3 · Điều dưỡng", "Khoa Sản · Điều dưỡng"),
              ("nv6.demo", "NV6 · Điều dưỡng", "Khoa Sản · Điều dưỡng"),
              ("nv9.demo", "NV9 · Điều dưỡng", "Khoa Sản · Điều dưỡng"),
              ("nv12.demo", "NV12 · Điều dưỡng", "Khoa Sản · Điều dưỡng"),
              ("bs3.demo", "BS3 · Bác sĩ", "Khoa Sản · Bác sĩ")]


def seed_demo(time_limit: float | None = None) -> None:
    """Tạo dữ liệu giả lập khi chạy lần đầu: 8 khoa (15 lịch theo chức danh), các tài khoản demo (mật khẩu demo);
    Khoa Sản có 3 kỳ lịch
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
    demo_ids = [did for did, _, _ in DEMO_DEPTS]
    marks = ",".join("?" * len(demo_ids))
    for old, new in _DEMO_RENAMES.items():         # bỏ chữ "(giả lập)" trong tên khoa của dữ liệu demo cũ
        store.run(f"UPDATE dept SET name=? WHERE name=? AND id IN ({marks})", new, old, *demo_ids)
        store.run(f"UPDATE dept_group SET khoa=? WHERE khoa=? AND dept IN ({marks})", new, old, *demo_ids)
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
