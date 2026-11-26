"""Lưu dữ liệu của ứng dụng trên máy này (SQLite, thư viện có sẵn của Python).

Lưu: khoa, tài khoản, vai trò theo khoa, các kỳ lịch (file Excel nền + lịch hiện tại),
yêu cầu nghỉ, yêu cầu đổi ca, nguyện vọng ca, ca trống chờ người thay, thông báo, nhật ký sửa.

File mặc định: data/local/sc04.db (đã có trong .gitignore, không đưa lên GitHub).
Đặt biến môi trường SC04_DB để dùng file khác (kiểm thử dùng file tạm).
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "local" / "sc04.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS dept (
  id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE, ruleset TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS account (
  username TEXT PRIMARY KEY, display TEXT NOT NULL, pw_hash TEXT NOT NULL, salt TEXT NOT NULL,
  active INTEGER NOT NULL DEFAULT 1, locked INTEGER NOT NULL DEFAULT 0, fails INTEGER NOT NULL DEFAULT 0,
  is_admin INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS assignment (
  username TEXT NOT NULL, dept TEXT NOT NULL, role TEXT NOT NULL, staff TEXT NOT NULL DEFAULT '',
  PRIMARY KEY (username, dept));
CREATE TABLE IF NOT EXISTS period (
  id INTEGER PRIMARY KEY AUTOINCREMENT, dept TEXT NOT NULL, start TEXT NOT NULL, end TEXT NOT NULL,
  status TEXT NOT NULL, locked_by TEXT, locked_at TEXT, name TEXT NOT NULL, source BLOB NOT NULL,
  grid TEXT NOT NULL, pinned TEXT NOT NULL, blocked TEXT NOT NULL, fills TEXT NOT NULL,
  adjusted TEXT NOT NULL DEFAULT '[]', origin TEXT, note TEXT, solve_sec REAL, version TEXT NOT NULL);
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
"""

_lock = threading.RLock()


def db_path() -> Path:
    return Path(os.environ.get("SC04_DB") or DEFAULT_DB)


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """Một kết nối cho một thao tác; tự commit khi xong, rollback khi lỗi."""
    p = db_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with _lock:
        con = sqlite3.connect(p)
        con.row_factory = sqlite3.Row
        try:
            con.executescript(SCHEMA)
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()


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


# ---------- Chuyển đổi lịch <-> JSON -------------------------------------------------------

def grid_to_json(grid: dict[tuple[str, int], str]) -> str:
    return json.dumps([[s, d, v] for (s, d), v in sorted(grid.items())], ensure_ascii=False)


def grid_from_json(text: str) -> dict[tuple[str, int], str]:
    return {(s, int(d)): v for s, d, v in json.loads(text or "[]")}


def cells_to_json(cells: set[tuple[str, int]]) -> str:
    return json.dumps(sorted([s, d] for s, d in cells), ensure_ascii=False)


def cells_from_json(text: str) -> set[tuple[str, int]]:
    return {(s, int(d)) for s, d in json.loads(text or "[]")}
