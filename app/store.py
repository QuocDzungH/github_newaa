"""Lưu dữ liệu của ứng dụng trên máy này (SQLite, thư viện có sẵn của Python).

Lưu: khoa, tài khoản, phiên đăng nhập, vai trò theo khoa, các kỳ lịch (file Excel nền + lịch hiện tại),
yêu cầu nghỉ, yêu cầu đổi ca, nguyện vọng ca, ca trống chờ người thay, thông báo, nhật ký sửa,
sổ giờ thừa (số dư đầu, điều chỉnh tay), năm vào làm, ngày lễ và ngày sự kiện của khoa.

File mặc định: data/local/sc04.db (đã có trong .gitignore, không đưa lên GitHub).
Đặt biến môi trường SC04_DB để dùng file khác (kiểm thử dùng file tạm).

Giao dịch: mọi lệnh trong `with transaction():` dùng chung một kết nối và được ghi cùng lúc khi
khối lệnh xong; có lỗi giữa chừng thì không ghi gì. Chỉ một luồng (phiên trình duyệt) đọc/ghi CSDL
tại một thời điểm, nên kiểm tra rồi ghi trong cùng giao dịch không bị phiên khác chen vào.
"""
from __future__ import annotations

import json
import os
import sqlite3
import tempfile
import threading
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "local" / "sc04.db"
BACKUP_KEEP = 10                 # số bản tự sao lưu giữ lại
SQLITE_MAGIC = b"SQLite format 3\x00"

SCHEMA = """
CREATE TABLE IF NOT EXISTS dept (
  id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE, ruleset TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS account (
  username TEXT PRIMARY KEY, display TEXT NOT NULL, pw_hash TEXT NOT NULL, salt TEXT NOT NULL,
  active INTEGER NOT NULL DEFAULT 1, locked INTEGER NOT NULL DEFAULT 0, fails INTEGER NOT NULL DEFAULT 0,
  is_admin INTEGER NOT NULL DEFAULT 0, locked_at TEXT);
CREATE TABLE IF NOT EXISTS session (
  token_hash TEXT PRIMARY KEY, username TEXT NOT NULL, created TEXT NOT NULL, expires TEXT NOT NULL, dept TEXT);
CREATE TABLE IF NOT EXISTS assignment (
  username TEXT NOT NULL, dept TEXT NOT NULL, role TEXT NOT NULL, staff TEXT NOT NULL DEFAULT '',
  PRIMARY KEY (username, dept));
CREATE TABLE IF NOT EXISTS period (
  id INTEGER PRIMARY KEY AUTOINCREMENT, dept TEXT NOT NULL, start TEXT NOT NULL, end TEXT NOT NULL,
  status TEXT NOT NULL, locked_by TEXT, locked_at TEXT, name TEXT NOT NULL, source BLOB NOT NULL,
  grid TEXT NOT NULL, pinned TEXT NOT NULL, blocked TEXT NOT NULL, fills TEXT NOT NULL,
  adjusted TEXT NOT NULL DEFAULT '[]', origin TEXT, note TEXT, solve_sec REAL, version TEXT NOT NULL,
  saved_at TEXT, saved_by TEXT, called_in TEXT NOT NULL DEFAULT '[]');
CREATE TABLE IF NOT EXISTS leave_req (
  id INTEGER PRIMARY KEY AUTOINCREMENT, dept TEXT NOT NULL, staff TEXT NOT NULL, start TEXT NOT NULL,
  end TEXT NOT NULL, code TEXT NOT NULL, reason TEXT, created TEXT NOT NULL, status TEXT NOT NULL,
  late INTEGER NOT NULL DEFAULT 0, note TEXT, decided_by TEXT, decided_at TEXT);
CREATE TABLE IF NOT EXISTS swap_req (
  id INTEGER PRIMARY KEY AUTOINCREMENT, dept TEXT NOT NULL, period INTEGER NOT NULL, kind TEXT NOT NULL,
  from_staff TEXT NOT NULL, to_staff TEXT NOT NULL, give_day TEXT NOT NULL, take_day TEXT,
  reason TEXT, created TEXT NOT NULL, status TEXT NOT NULL, note TEXT, decided_by TEXT, decided_at TEXT);
CREATE TABLE IF NOT EXISTS vacancy (
  id INTEGER PRIMARY KEY AUTOINCREMENT, period INTEGER NOT NULL, day INTEGER NOT NULL, shift TEXT NOT NULL,
  left_staff TEXT NOT NULL, filled INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS notice (
  id INTEGER PRIMARY KEY AUTOINCREMENT, dept TEXT NOT NULL, staff TEXT NOT NULL, text TEXT NOT NULL,
  created TEXT NOT NULL, seen INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS dept_rule (
  dept TEXT PRIMARY KEY, data TEXT NOT NULL, updated TEXT, by TEXT);
CREATE TABLE IF NOT EXISTS dept_group (
  dept TEXT PRIMARY KEY, khoa TEXT NOT NULL, chuc_danh TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS pref (
  id INTEGER PRIMARY KEY AUTOINCREMENT, dept TEXT NOT NULL, staff TEXT NOT NULL, day TEXT NOT NULL,
  kind TEXT NOT NULL, note TEXT, created TEXT NOT NULL, UNIQUE (dept, staff, day));
CREATE TABLE IF NOT EXISTS edit_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT, period INTEGER NOT NULL, at TEXT NOT NULL, by TEXT NOT NULL,
  staff TEXT NOT NULL, day TEXT NOT NULL, before TEXT, after TEXT, reason TEXT);
CREATE TABLE IF NOT EXISTS staff_profile (
  dept TEXT NOT NULL, staff TEXT NOT NULL, start_year INTEGER, note TEXT, PRIMARY KEY (dept, staff));
CREATE TABLE IF NOT EXISTS ot_opening (
  dept TEXT NOT NULL, staff TEXT NOT NULL, hours INTEGER NOT NULL, note TEXT, updated TEXT, by TEXT,
  PRIMARY KEY (dept, staff));
CREATE TABLE IF NOT EXISTS ot_adjust (
  id INTEGER PRIMARY KEY AUTOINCREMENT, dept TEXT NOT NULL, staff TEXT NOT NULL, period INTEGER NOT NULL,
  hours INTEGER NOT NULL, reason TEXT NOT NULL, at TEXT NOT NULL, by TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS dept_holiday (
  dept TEXT NOT NULL, day TEXT NOT NULL, name TEXT, updated TEXT, by TEXT, PRIMARY KEY (dept, day));
CREATE TABLE IF NOT EXISTS event_day (
  dept TEXT NOT NULL, day TEXT NOT NULL, d_need INTEGER NOT NULL, n_need INTEGER NOT NULL, note TEXT,
  updated TEXT, by TEXT, PRIMARY KEY (dept, day));
"""

# Cột thêm sau bản đầu tiên. CSDL tạo từ bản cũ được bổ sung các cột này khi mở (không mất dữ liệu).
ADDED_COLUMNS = [
    ("account", "locked_at", "TEXT"),
    ("period", "saved_at", "TEXT"),
    ("period", "saved_by", "TEXT"),
    ("period", "called_in", "TEXT NOT NULL DEFAULT '[]'"),
]
SCHEMA_VERSION = 2
REQUIRED_TABLES = {"dept", "account", "assignment", "period"}

_lock = threading.RLock()
_local = threading.local()


def db_path() -> Path:
    return Path(os.environ.get("SC04_DB") or DEFAULT_DB)


def backup_dir() -> Path:
    return db_path().parent / "backups"


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def _prepare(con: sqlite3.Connection) -> None:
    """Tạo bảng còn thiếu và thêm cột mới cho CSDL bản cũ (một lần cho mỗi file, theo PRAGMA user_version)."""
    if con.execute("PRAGMA user_version").fetchone()[0] >= SCHEMA_VERSION:
        return
    con.executescript(SCHEMA)
    for table, col, ddl in ADDED_COLUMNS:
        have = {r[1] for r in con.execute(f"PRAGMA table_info({table})")}
        if col not in have:
            con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")
    con.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    con.commit()


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """Một kết nối cho một thao tác; tự commit khi xong, rollback khi lỗi.
    Gọi bên trong `transaction()` thì dùng lại kết nối của giao dịch đó."""
    con = getattr(_local, "con", None)
    if con is not None:
        yield con
        return
    p = db_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with _lock:
        con = sqlite3.connect(p)
        con.row_factory = sqlite3.Row
        _local.con = con
        try:
            _prepare(con)
            yield con
            con.commit()
        except BaseException:
            con.rollback()
            raise
        finally:
            _local.con = None
            con.close()


@contextmanager
def transaction() -> Iterator[sqlite3.Connection]:
    """Gộp nhiều lệnh đọc/ghi: ghi tất cả khi khối lệnh xong, không ghi gì nếu có lỗi giữa chừng."""
    with connect() as con:
        yield con


def rows(sql: str, *args: Any) -> list[dict]:
    with connect() as con:
        return [dict(r) for r in con.execute(sql, args).fetchall()]


def row(sql: str, *args: Any) -> dict | None:
    r = rows(sql, *args)
    return r[0] if r else None


def run(sql: str, *args: Any) -> int:
    """Chạy lệnh ghi; trả về id dòng vừa thêm (nếu có)."""
    with connect() as con:
        cur = con.execute(sql, args)
        return cur.lastrowid or 0


def is_empty() -> bool:
    return row("SELECT COUNT(*) AS n FROM dept")["n"] == 0


# ---------- Sao lưu, khôi phục --------------------------------------------------------------

def _copy_db(src: Path, dst: Path) -> None:
    """Chép toàn bộ CSDL `src` sang `dst` bằng API sao lưu của SQLite (an toàn cả khi đang có ghi)."""
    a = sqlite3.connect(src)
    try:
        b = sqlite3.connect(dst)
        try:
            a.backup(b)
        finally:
            b.close()
    finally:
        a.close()


def backup_bytes() -> bytes:
    """Toàn bộ CSDL hiện tại dưới dạng file .db."""
    with connect():
        pass                                     # bảo đảm file đã có và đủ bảng
    with _lock:
        fd, tmp = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            _copy_db(db_path(), Path(tmp))
            return Path(tmp).read_bytes()
        finally:
            os.unlink(tmp)


def backup_file(reason: str) -> Path:
    """Tự sao lưu CSDL vào data/local/backups/ trước một thao tác lớn; giữ BACKUP_KEEP bản mới nhất."""
    d = backup_dir()
    d.mkdir(parents=True, exist_ok=True)
    out = d / f"sc04_{datetime.now():%Y%m%d_%H%M%S}_{reason}.db"
    k = 1
    while out.exists():
        out = d / f"sc04_{datetime.now():%Y%m%d_%H%M%S}_{reason}_{k}.db"
        k += 1
    with _lock:
        if db_path().exists():
            _copy_db(db_path(), out)
        else:
            out.write_bytes(b"")
    olds = sorted(d.glob("sc04_*.db"), key=lambda f: f.stat().st_mtime, reverse=True)
    for f in olds[BACKUP_KEEP:]:
        try:
            f.unlink()
        except OSError:
            pass
    return out


def backups() -> list[Path]:
    """Các bản tự sao lưu, mới nhất trước."""
    d = backup_dir()
    return sorted(d.glob("sc04_*.db"), key=lambda f: f.stat().st_mtime, reverse=True) if d.exists() else []


def check_backup(data: bytes) -> list[str]:
    """Lỗi của một file sao lưu tải lên (rỗng = dùng được)."""
    if not data.startswith(SQLITE_MAGIC):
        return ["File không phải file sao lưu của ứng dụng (.db). Chọn file tải từ nút “Tải file sao lưu”."]
    fd, tmp = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        Path(tmp).write_bytes(data)
        con = sqlite3.connect(tmp)
        try:
            ok = con.execute("PRAGMA integrity_check").fetchone()[0]
            if ok != "ok":
                return ["File sao lưu bị hỏng. Chọn bản sao lưu khác."]
            tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            missing = REQUIRED_TABLES - tables
            if missing:
                return ["File sao lưu thiếu dữ liệu (" + ", ".join(sorted(missing)) + "). Chọn bản sao lưu khác."]
            admins = con.execute("SELECT COUNT(*) FROM account WHERE is_admin=1 AND active=1").fetchone()[0]
            if not admins:
                return ["File sao lưu không có tài khoản quản trị nào đang bật, khôi phục xong sẽ không ai quản trị được."]
        finally:
            con.close()
    except sqlite3.DatabaseError:
        return ["File sao lưu bị hỏng. Chọn bản sao lưu khác."]
    finally:
        os.unlink(tmp)
    return []


def restore_bytes(data: bytes) -> None:
    """Thay toàn bộ CSDL bằng file sao lưu (đã kiểm tra bằng check_backup). Phiên đăng nhập cũ bị xóa."""
    fd, tmp = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        Path(tmp).write_bytes(data)
        with _lock:
            p = db_path()
            p.parent.mkdir(parents=True, exist_ok=True)
            _copy_db(Path(tmp), p)
            with connect() as con:                # nâng cấp bảng nếu bản sao lưu từ bản cũ
                con.execute("DELETE FROM session")
    finally:
        os.unlink(tmp)


def wipe() -> None:
    """Xóa file CSDL (đặt lại dữ liệu demo; gọi sau khi đã tự sao lưu)."""
    with _lock:
        p = db_path()
        for f in (p, p.with_name(p.name + "-journal")):
            if f.exists():
                f.unlink()


# ---------- Chuyển đổi lịch <-> JSON -------------------------------------------------------

def grid_to_json(grid: dict[tuple[str, int], str]) -> str:
    return json.dumps([[s, d, v] for (s, d), v in sorted(grid.items())], ensure_ascii=False)


def grid_from_json(text: str) -> dict[tuple[str, int], str]:
    return {(s, int(d)): v for s, d, v in json.loads(text or "[]")}


def cells_to_json(cells: set[tuple[str, int]]) -> str:
    return json.dumps(sorted([s, d] for s, d in cells), ensure_ascii=False)


def cells_from_json(text: str) -> set[tuple[str, int]]:
    return {(s, int(d)) for s, d in json.loads(text or "[]")}
