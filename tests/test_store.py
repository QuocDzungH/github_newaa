"""Kiểm thử phần lưu trữ: giao dịch, nâng cấp CSDL bản cũ, sao lưu và khôi phục."""
from __future__ import annotations

import sqlite3

import pytest

from app import store


def test_transaction_writes_all_or_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv("SC04_DB", str(tmp_path / "t.db"))
    store.run("INSERT INTO dept (id, name, ruleset) VALUES ('a', 'Khoa A', 'x')")
    with pytest.raises(RuntimeError):
        with store.transaction():
            store.run("INSERT INTO dept (id, name, ruleset) VALUES ('b', 'Khoa B', 'x')")
            assert store.row("SELECT 1 AS ok FROM dept WHERE id='b'")        # trong giao dịch thấy dòng vừa thêm
            raise RuntimeError("lỗi giữa chừng")
    assert store.row("SELECT 1 FROM dept WHERE id='b'") is None                # không ghi gì
    with store.transaction():
        store.run("INSERT INTO dept (id, name, ruleset) VALUES ('c', 'Khoa C', 'x')")
        store.run("UPDATE dept SET name='Khoa A mới' WHERE id='a'")
    assert {r["id"] for r in store.rows("SELECT id FROM dept")} == {"a", "c"}


def test_old_database_is_upgraded_without_losing_data(tmp_path, monkeypatch):
    p = tmp_path / "cu.db"
    con = sqlite3.connect(p)
    con.executescript("""
        CREATE TABLE account (username TEXT PRIMARY KEY, display TEXT NOT NULL, pw_hash TEXT NOT NULL,
          salt TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, locked INTEGER NOT NULL DEFAULT 0,
          fails INTEGER NOT NULL DEFAULT 0, is_admin INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE period (id INTEGER PRIMARY KEY AUTOINCREMENT, dept TEXT NOT NULL, start TEXT NOT NULL,
          end TEXT NOT NULL, status TEXT NOT NULL, locked_by TEXT, locked_at TEXT, name TEXT NOT NULL,
          source BLOB NOT NULL, grid TEXT NOT NULL, pinned TEXT NOT NULL, blocked TEXT NOT NULL, fills TEXT NOT NULL,
          adjusted TEXT NOT NULL DEFAULT '[]', origin TEXT, note TEXT, solve_sec REAL, version TEXT NOT NULL);
        INSERT INTO account (username, display, pw_hash, salt) VALUES ('nv1.demo', 'NV1', 'h', 's');
    """)
    con.commit()
    con.close()
    monkeypatch.setenv("SC04_DB", str(p))
    assert store.row("SELECT username, locked_at FROM account") == {"username": "nv1.demo", "locked_at": None}
    cols = {r["name"] for r in store.rows("PRAGMA table_info(period)")}
    assert {"saved_at", "saved_by", "called_in"} <= cols
    assert store.rows("SELECT * FROM session") == [] and store.rows("SELECT * FROM event_day") == []


def test_backup_check_and_restore(tmp_path, monkeypatch):
    monkeypatch.setenv("SC04_DB", str(tmp_path / "goc.db"))
    store.run("INSERT INTO dept (id, name, ruleset) VALUES ('a', 'Khoa A', 'x')")
    store.run("INSERT INTO account (username, display, pw_hash, salt, is_admin) VALUES ('ad', 'Quản trị', 'h', 's', 1)")
    data = store.backup_bytes()
    assert data.startswith(store.SQLITE_MAGIC) and store.check_backup(data) == []
    assert store.check_backup(b"khong phai file") and store.check_backup(store.SQLITE_MAGIC + b"\x00" * 50)
    store.run("DELETE FROM dept")
    store.run("INSERT INTO session (token_hash, username, created, expires) VALUES ('x', 'ad', 'a', 'b')")
    out = store.backup_file("thu")
    assert out.exists() and store.backups()[0] == out
    store.restore_bytes(data)
    assert store.row("SELECT name FROM dept WHERE id='a'")["name"] == "Khoa A"
    assert store.rows("SELECT * FROM session") == []                         # phiên cũ bị xóa khi khôi phục


def test_backup_without_admin_is_rejected(tmp_path, monkeypatch):
    monkeypatch.setenv("SC04_DB", str(tmp_path / "x.db"))
    store.run("INSERT INTO account (username, display, pw_hash, salt) VALUES ('nv', 'NV', 'h', 's')")
    assert any("quản trị" in e for e in store.check_backup(store.backup_bytes()))
