"""Luồng chỉ đọc trên trình duyệt thật: đăng nhập, chọn khoa, điều hướng theo vai trò, khả năng truy cập.
Mỗi trang được chụp ở cỡ máy tính và điện thoại vào data/local/ui_shots/."""
from __future__ import annotations

import re

import pytest
from playwright.sync_api import expect

from tests.e2e.conftest import assert_no_exception, click, go, login, nav_labels, shoot, title, wait_idle

XEP_PAGES = ["Các kỳ lịch", "Xếp / sửa lịch", "Điều chỉnh sau chốt", "Yêu cầu nghỉ chờ duyệt", "Giờ thừa, nghỉ bù",
             "Nhân sự", "Nhập / xuất Excel", "Điều kiện xếp lịch", "Tài khoản của tôi"]
XEM_PAGES = ["Lịch của tôi", "Yêu cầu của tôi", "Lịch cả khoa", "Giờ, phép của tôi", "Tài khoản của tôi"]
ADMIN_PAGES = ["Các khoa", "Tài khoản", "Gán vai trò", "Sao lưu dữ liệu", "Tài khoản của tôi"]


def enter_first_dept(page) -> None:
    """Đang ở trang chọn khoa: bước 1 chọn khoa đầu tiên (khoa người dùng xếp lịch đứng đầu),
    bước 2 vào lịch đầu tiên được phép (Điều dưỡng trước)."""
    if title(page) != "Chọn khoa để làm việc":
        return
    click(page, "Chọn khoa", exact=True)
    page.get_by_role("button", name=re.compile(r"^Vào lịch")).first.click()
    wait_idle(page)


# ------------------------------------ đăng nhập ------------------------------------

def test_login_page_renders(page):
    assert_no_exception(page)
    assert "Xếp lịch trực" in title(page)
    expect(page.get_by_label("Tên đăng nhập")).to_be_visible()
    shoot(page, "01_login")


def test_wrong_password_shows_error(page):
    login(page, "ddt.demo", "sai")
    expect(page.get_by_text(re.compile("Sai tên đăng nhập"))).to_be_visible()
    assert title(page).endswith("Xếp lịch trực")


def test_staff_lands_on_my_schedule(page):
    click(page, "NV3 · Điều dưỡng", exact=True)
    assert_no_exception(page)
    assert title(page) == "Lịch của tôi"


def test_demo_scheduler_khoa_then_schedule(page):
    """Đăng nhập demo "Xếp lịch" → bước 1 chọn khoa → bước 2 chọn lịch Điều dưỡng / Bác sĩ."""
    click(page, "Vào với vai trò xếp lịch", exact=True)
    assert title(page) == "Chọn khoa để làm việc"
    shoot(page, "02b_xep_lich_chon_khoa")
    click(page, "Chọn khoa", exact=True)                 # khoa đầu tiên; mọi khoa lâm sàng có 2 lịch
    assert_no_exception(page)
    expect(page.get_by_text(re.compile(r"Bước 2/2"))).to_be_visible()
    expect(page.get_by_role("button", name="Vào lịch Điều dưỡng")).to_be_visible()
    expect(page.get_by_role("button", name="Vào lịch Bác sĩ")).to_be_visible()
    shoot(page, "03_chon_lich")
    click(page, "Vào lịch Bác sĩ", exact=True)
    assert_no_exception(page)
    assert title(page) == "Các kỳ lịch"


# ------------------------------------ chọn khoa ------------------------------------

def test_choose_dept_then_switch(page):
    login(page, "ddt.demo")
    assert title(page) == "Chọn khoa để làm việc"
    shoot(page, "02_chon_khoa")
    enter_first_dept(page)
    assert_no_exception(page)
    assert title(page) == "Các kỳ lịch"
    click(page, "Đổi khoa", exact=True, scope=page.locator('[data-testid="stSidebar"]'))
    assert title(page) == "Chọn khoa để làm việc"


def test_two_step_choose_for_multi_title_dept(page):
    login(page, "tk.demo")
    if title(page) != "Chọn khoa để làm việc":
        pytest.skip("tk.demo không có khoa nhiều chức danh trong dữ liệu giả lập này")
    click(page, "Chọn khoa", exact=True)
    expect(page.get_by_text(re.compile(r"Bước 2/2"))).to_be_visible()
    shoot(page, "03_chon_chuc_danh")
    page.get_by_role("button", name=re.compile(r"^Vào lịch")).first.click()
    wait_idle(page)
    assert_no_exception(page)


# ----------------------------------- điều hướng -----------------------------------

@pytest.mark.parametrize("user,expected", [("ddt.demo", XEP_PAGES), ("nv3.demo", XEM_PAGES),
                                           ("admin.demo", ADMIN_PAGES)])
def test_every_sidebar_page_loads(page, user, expected):
    login(page, user)
    enter_first_dept(page)
    labels = nav_labels(page)
    for want in expected:
        assert any(lbl.startswith(want) for lbl in labels), f"thiếu trang “{want}” trong thanh bên: {labels}"
    for i, want in enumerate(expected):
        go(page, want)
        assert_no_exception(page)
        shoot(page, f"10_{user.split('.')[0]}_{i:02d}_{want}")


# -------------------------------- khả năng truy cập --------------------------------

def _axe_serious(page) -> list[str]:
    from axe_playwright_python.sync_playwright import Axe
    res = Axe().run(page)
    return [f"{v['id']} ({v['impact']}): {v['help']} · {len(v['nodes'])} chỗ"
            for v in res.response["violations"] if v.get("impact") in ("serious", "critical")]


@pytest.mark.parametrize("user", [None, "ddt.demo", "nv3.demo"])
def test_accessibility_no_serious_violations(page, user):
    """Kiểm tra axe-core: tương phản màu, nhãn ô nhập, vai trò nút. Chỉ chặn lỗi mức serious / critical."""
    if user:
        login(page, user)
        enter_first_dept(page)
    bad = _axe_serious(page)
    assert not bad, "\n".join(bad)
