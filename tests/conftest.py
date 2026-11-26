import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Ngày cố định cho kiểm thử ứng dụng nhiều người dùng (kỳ chứa hôm nay: 26/11–25/12/2026).
os.environ.setdefault("SC04_TODAY", "2026-11-28")
os.environ.setdefault("SC04_SEED_TIME", "5")


@pytest.fixture(scope="session")
def seeded_db_file():
    """Tạo dữ liệu giả lập một lần cho cả phiên kiểm thử (xếp 2 kỳ lịch mất ~10 giây)."""
    from app import domain as dm
    d = Path(tempfile.mkdtemp(prefix="sc04_"))
    src = d / "seed.db"
    old = os.environ.get("SC04_DB")
    os.environ["SC04_DB"] = str(src)
    dm.seed_demo()
    if old is None:
        del os.environ["SC04_DB"]
    else:
        os.environ["SC04_DB"] = old
    yield src
    shutil.rmtree(d, ignore_errors=True)


@pytest.fixture
def db(seeded_db_file, tmp_path, monkeypatch):
    """Bản sao riêng của dữ liệu giả lập cho từng test."""
    p = tmp_path / "sc04.db"
    shutil.copy(seeded_db_file, p)
    monkeypatch.setenv("SC04_DB", str(p))
    return p
