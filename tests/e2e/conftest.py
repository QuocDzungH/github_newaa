"""Kiểm thử giao diện bằng trình duyệt thật (Playwright): mở app Streamlit trên cổng trống với CSDL tạm.

Chỉ chạy khi đặt SC04_E2E=1 (xem demo_for_linux/run_e2e.sh), để `pytest` thường không cần trình duyệt.
Mỗi file kiểm thử dùng một máy chủ và một bản sao CSDL giả lập riêng, nên thao tác lưu / chốt không ảnh hưởng file khác.
Ảnh chụp màn hình ghi vào data/local/ui_shots/ (nằm trong .gitignore).
"""
from __future__ import annotations

import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

if os.environ.get("SC04_E2E", "").strip() not in ("1", "true", "yes"):
    collect_ignore_glob = ["test_*.py"]

ROOT = Path(__file__).resolve().parents[2]
SHOTS = ROOT / "data" / "local" / "ui_shots"
WIDTHS = {"desktop": (1440, 900), "mobile": (390, 844)}
DEMO_PASSWORD = "demo"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def app_url(seeded_db_file, tmp_path_factory):
    """Khởi động `streamlit run` với bản sao CSDL giả lập; trả về địa chỉ gốc, tắt máy chủ khi xong file."""
    db = tmp_path_factory.mktemp("e2e") / "sc04.db"
    shutil.copy(seeded_db_file, db)
    port = _free_port()
    env = {**os.environ, "SC04_DB": str(db), "PYTHONUTF8": "1"}
    log = (db.parent / "streamlit.log").open("w")
    proc = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", "app/streamlit_app.py",
         "--server.address", "127.0.0.1", "--server.port", str(port), "--server.headless", "true",
         "--browser.gatherUsageStats", "false", "--theme.base", "light"],
        cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 60
    while time.time() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"Streamlit dừng sớm, xem {log.name}")
        try:
            with urllib.request.urlopen(f"{url}/_stcore/health", timeout=2) as r:
                if r.status == 200:
                    break
        except OSError:
            time.sleep(0.5)
    else:
        proc.kill()
        raise RuntimeError(f"Streamlit không lên sau 60 giây, xem {log.name}")
    yield url
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
    log.close()


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args, pytestconfig):
    """Mặc định dùng Chrome đã cài trên máy (không cần tải trình duyệt). Đổi bằng --browser-channel."""
    args = dict(browser_type_launch_args)
    if not pytestconfig.getoption("--browser-channel", default=None):
        args["channel"] = os.environ.get("SC04_BROWSER_CHANNEL", "chrome")
    return args


@pytest.fixture
def page(page, app_url):
    page.set_viewport_size({"width": WIDTHS["desktop"][0], "height": WIDTHS["desktop"][1]})
    page.set_default_timeout(30_000)
    page.goto(app_url)
    wait_idle(page)
    return page


# ----------------------------- hàm dùng chung cho các test -----------------------------

def wait_idle(page, timeout: float = 120_000) -> None:
    """Chờ Streamlit chạy xong lượt hiện tại (sau khi tải trang hoặc bấm nút)."""
    page.wait_for_selector('[data-testid="stApp"]', timeout=timeout)
    page.wait_for_timeout(300)               # cho lượt chạy mới kịp bắt đầu sau một cú bấm
    page.wait_for_function(
        """() => { const a = document.querySelector('[data-testid="stApp"]');
                   return a && a.getAttribute('data-test-script-state') !== 'running'; }""",
        timeout=timeout)


def assert_no_exception(page) -> None:
    errs = page.locator('[data-testid="stException"]')
    assert errs.count() == 0, errs.first.inner_text()


def title(page) -> str:
    return page.locator("h1").first.inner_text().strip()


def click(page, name: str | re.Pattern, exact: bool = False, scope=None) -> None:
    (scope or page).get_by_role("button", name=name, exact=exact).first.click()
    wait_idle(page)


def login(page, username: str, password: str = DEMO_PASSWORD) -> None:
    page.get_by_label("Tên đăng nhập").fill(username)
    page.get_by_label("Mật khẩu").fill(password)
    click(page, "Đăng nhập", exact=True)


def nav_labels(page) -> list[str]:
    links = page.locator('[data-testid="stSidebarNav"] a')
    return [t.strip() for t in links.all_inner_texts()]


def go(page, label_prefix: str) -> None:
    """Bấm một trang trong thanh bên theo phần đầu tên (tên có thể kèm số việc chờ, vd. "(3)")."""
    page.locator('[data-testid="stSidebarNav"] a').filter(has_text=label_prefix).first.click()
    wait_idle(page)


def shoot(page, name: str) -> None:
    """Chụp trang hiện tại ở cả hai cỡ màn hình vào data/local/ui_shots/."""
    SHOTS.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^\w.-]+", "_", name)
    for tag, (w, h) in WIDTHS.items():
        page.set_viewport_size({"width": w, "height": h})
        page.wait_for_timeout(300)
        page.screenshot(path=str(SHOTS / f"{safe}__{tag}.png"), full_page=True)
    page.set_viewport_size({"width": WIDTHS["desktop"][0], "height": WIDTHS["desktop"][1]})
