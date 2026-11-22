"""Kiểm thử màn hình Streamlit (không cần trình duyệt): mở dữ liệu giả lập, xếp lịch, tạo tháng sau."""
from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from roster_core.validator import RULES

ROOT = Path(__file__).resolve().parent.parent
APP = str(ROOT / "app" / "streamlit_app.py")
N_HARD = sum(1 for k in RULES if k.startswith("V"))


def _button(buttons, text):
    return next(b for b in buttons if text in b.label)


def test_app_starts_without_roster():
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    assert any("Chưa có lịch" in i.value for i in at.info)
    assert any(b.label.startswith("➕ Tạo lịch Tháng") for b in at.button)


def test_open_sample_solve_then_create_next_month():
    at = AppTest.from_file(APP, default_timeout=120).run()
    at.sidebar.slider[0].set_value(5)
    _button(at.sidebar.button, "Mở kịch bản này").click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert any("LỊCH TRỰC THÁNG 12. 2026" in s.value for s in at.subheader)
    assert any("Tải file Excel" in b.label for b in at.get("download_button"))

    _button(at.button, "Xếp lịch giúp tôi").click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.success and f"{N_HARD}/{N_HARD}" in at.success[0].value
    assert at.metric[0].value == f"{N_HARD}/{N_HARD}"
    assert len(at.tabs) == 2

    _button(at.button, "Tạo lịch Tháng 1/2027").click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert any("LỊCH TRỰC THÁNG 1. 2027" in s.value for s in at.subheader)
    assert any("Quay lại lịch Tháng 12/2026" in b.label for b in at.button)
    assert any(b.label == "➕ Tạo lịch Tháng 2/2027" for b in at.button)


def test_infeasible_sample_keeps_roster_and_explains():
    at = AppTest.from_file(APP, default_timeout=120).run()
    at.sidebar.slider[0].set_value(5)
    at.sidebar.selectbox[0].set_value("thieu_nguoi")
    _button(at.sidebar.button, "Mở kịch bản này").click()
    at.run()
    _button(at.button, "Xếp lịch giúp tôi").click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.error and "Không xếp được lịch" in at.error[0].value
    assert any("11/12" in str(m.value) for m in at.markdown)
