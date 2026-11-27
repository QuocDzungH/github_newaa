"""Luồng Xếp / sửa lịch trên trình duyệt thật: sửa ô trên bảng lịch (JS), lưu nháp, máy xếp, chốt, mở lại chốt.
Chạy theo thứ tự trong một test vì các bước nối tiếp nhau trên cùng một kỳ lịch."""
from __future__ import annotations

import re

from playwright.sync_api import expect

from tests.e2e.conftest import assert_no_exception, click, go, login, shoot, wait_idle
from tests.e2e.test_flows import enter_first_dept

SAVE = re.compile(r"Lưu nháp \((\d+)\)")


def _dialog(page):
    return page.locator('[role="dialog"]')


def _unlock(page, reason: str = "Kiểm thử e2e mở lại chốt") -> None:
    click(page, "🔓 Mở lại chốt", exact=True)
    dlg = _dialog(page)
    dlg.get_by_label(re.compile("Lý do mở lại chốt")).fill(reason)
    click(page, "Mở lại chốt", exact=True, scope=dlg)
    assert_no_exception(page)


def _save_count(page) -> int:
    btn = page.get_by_role("button", name=SAVE).first
    return int(SAVE.search(btn.inner_text()).group(1))


def _edit_one_cell(page) -> None:
    """Chọn ô đầu tiên đang trống hoặc khác mã trên thanh công cụ của bảng, rồi bấm một mã ca."""
    grid = page.locator(".rg")
    expect(grid).to_be_visible(timeout=30_000)
    codes = grid.locator(".rg-toolbar button[data-code]")
    cell = grid.locator('td.c[data-r="0"][data-c="0"]')
    cell.click()
    current = cell.inner_text().strip()
    pick = next(c for c in codes.all() if c.get_attribute("data-code") != current)
    pick.click()
    page.mouse.move(5, 5)                 # rời bảng: bảng gửi ngay phần vừa sửa về Streamlit
    wait_idle(page)


def test_edit_save_solve_lock_unlock(page):
    login(page, "ddt.demo")
    enter_first_dept(page)
    go(page, "Xếp / sửa lịch")
    assert_no_exception(page)
    if page.get_by_role("button", name="🔓 Mở lại chốt").count():
        _unlock(page)                     # kỳ mặc định đã chốt: mở lại để có Nháp mà sửa
    shoot(page, "20_xep_sua_truoc")

    # 1) sửa một ô -> nút Lưu nháp hiện số ô đang sửa
    _edit_one_cell(page)
    expect(page.get_by_role("button", name=SAVE).first).to_be_enabled(timeout=15_000)
    assert _save_count(page) >= 1

    # 2) lưu nháp -> thông báo, nút về (0) và bị khóa
    page.get_by_role("button", name=SAVE).first.click()
    wait_idle(page)
    assert_no_exception(page)
    expect(page.get_by_text(re.compile(r"Đã lưu nháp \d+ ô"))).to_be_visible()
    assert _save_count(page) == 0

    # 3) máy xếp (CP-SAT, mặc định tối đa 20 giây)
    click(page, "⚙️ Xếp lịch giúp tôi", exact=True)
    assert_no_exception(page)
    shoot(page, "21_xep_sua_sau_may_xep")
    if _save_count(page):
        page.get_by_role("button", name=SAVE).first.click()
        wait_idle(page)

    # 4) chốt lịch qua hộp thoại (tick xác nhận nếu còn lỗi quy tắc)
    click(page, "🔒 Chốt lịch", exact=True)
    dlg = _dialog(page)
    expect(dlg).to_be_visible()
    shoot(page, "22_hop_thoai_chot")
    if dlg.get_by_role("checkbox").count():
        dlg.get_by_role("checkbox").first.check()
        wait_idle(page)
    click(page, "Chốt lịch", exact=True, scope=dlg)
    assert_no_exception(page)
    expect(page.get_by_role("button", name="🔓 Mở lại chốt")).to_be_visible()

    # 5) mở lại chốt (bắt buộc lý do) -> về Nháp
    _unlock(page)
    expect(page.get_by_role("button", name="🔒 Chốt lịch")).to_be_visible()


def test_lock_blocked_while_unsaved(page):
    """Hiện tại: bấm Chốt khi còn ô chưa lưu chỉ hiện cảnh báo (ghi lại hành vi để so sánh khi thiết kế lại)."""
    login(page, "ddt.demo")
    enter_first_dept(page)
    go(page, "Xếp / sửa lịch")
    if page.get_by_role("button", name="🔓 Mở lại chốt").count():
        _unlock(page)
    _edit_one_cell(page)
    click(page, "🔒 Chốt lịch", exact=True)
    expect(page.get_by_text(re.compile(r"Còn \d+ ô chưa lưu"))).to_be_visible()
    assert _dialog(page).count() == 0
