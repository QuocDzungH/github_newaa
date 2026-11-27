"""Thành phần giao diện dùng chung: CSS, ô mã ca, nhãn trạng thái, nhãn "giả định",
bảng lịch chỉ xem, lịch tháng ô vuông, thẻ chỉ số, thông báo.

Nền trắng, ô có màu luôn dùng chữ tối (đọc được cả khi trình duyệt bật dark mode).
"""
from __future__ import annotations

from datetime import date, timedelta
from html import escape

import streamlit as st

from app import domain as dm
from app import service as svc
from roster_core.models import INPATIENT, RESERVE

PAGES: dict = {}          # trang theo tên, điền ở streamlit_app (dùng cho st.switch_page)
SHIFT_BG = {"D": "#FFE699", "N": "#9DC3E6", "AD": "#C6E0B4", "CN": "#5BC0DE", "P": "#B4A7E5", "NB": "#A9D18E",
            "1/2": "#F8CBAD", "16": "#F4B183"}
OTHER_BG = "#E7E6E6"          # M, L, B, KH, TL, O (màu giả định)
SUN_BG, HOL_BG = "#E2EFDA", "#F2CFE6"
LABEL = {"D": "Ca ngày 7h30–19h30", "N": "Ca đêm 19h30–7h30", "AD": "Hành chính 8h–17h", "CN": "Trực gọi tại nhà",
         "P": "Nghỉ phép", "NB": "Nghỉ bù giờ thừa", "1/2": "Nửa ngày", "16": "Ca 16 giờ", "M": "Nghỉ khác (M)",
         "L": "Nghỉ khác (L)", "B": "Nghỉ khác (B)", "KH": "Nghỉ khác (KH)", "TL": "Nghỉ khác (TL)", "O": "Nghỉ khác (O)"}
TIME = {"D": "7h30–19h30", "N": "19h30–7h30", "AD": "8h–17h", "CN": "Gọi tại nhà", "1/2": "Nửa ngày", "16": "16 giờ"}

CSS = """
<style>
:root{--sc-fg:#1f2328;--sc-muted:#5f6b72;--sc-line:#d6dbe0;--sc-ok:#1a7f37;--sc-okbg:#dcf3e2;--sc-warn:#8a5a00;
 --sc-warnbg:#fff1cc;--sc-err:#b42318;--sc-errbg:#fde7e5;--sc-info:#1d4f91;--sc-infobg:#e6f0fb;--sc-cell:#1a1a1a}
.sc-sh{display:inline-flex;align-items:center;justify-content:center;min-width:28px;height:23px;padding:0 5px;
 border-radius:5px;font-weight:700;font-size:12.5px;color:var(--sc-cell);background:#E7E6E6;line-height:1}
.sc-sh.empty{background:transparent;border:1px dashed var(--sc-line);color:var(--sc-muted);font-weight:500;font-size:11px}
.sc-pill{display:inline-flex;align-items:center;font-size:12px;font-weight:600;border-radius:999px;padding:1px 9px;white-space:nowrap}
.sc-pill.draft{background:#eef1f3;color:#4a555c}.sc-pill.lock{background:var(--sc-okbg);color:var(--sc-ok)}
.sc-pill.wait{background:var(--sc-warnbg);color:var(--sc-warn)}.sc-pill.no{background:var(--sc-errbg);color:var(--sc-err)}
.sc-pill.info{background:var(--sc-infobg);color:var(--sc-info)}.sc-pill.late{background:#fde3cf;color:#8a3b00}
.sc-assume{display:inline-flex;font-size:11px;font-weight:600;border:1px dashed #b07d00;color:#7a5600;background:#fff8e1;
 border-radius:4px;padding:0 5px;white-space:nowrap;vertical-align:1px;cursor:help}
.sc-kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}
@media (max-width:700px){.sc-kpis{grid-template-columns:repeat(2,minmax(0,1fr))}}
.sc-kpi{border:1px solid var(--sc-line);border-radius:10px;padding:10px 12px;display:flex;flex-direction:column;gap:2px;min-width:0;background:#fff;color:var(--sc-fg)}
.sc-kpi small{font-size:12px;color:var(--sc-muted);font-weight:500}
.sc-kpi b{font-size:21px;font-weight:700;font-variant-numeric:tabular-nums;line-height:1.3}
.sc-kpi em{font-style:normal;font-size:12px;color:var(--sc-muted)}
.sc-kpi.ok{box-shadow:inset 0 3px 0 var(--sc-ok)}.sc-kpi.warn{box-shadow:inset 0 3px 0 #d89b00}.sc-kpi.err{box-shadow:inset 0 3px 0 var(--sc-err)}
.sc-bell{border:1px solid #f0d27a;background:#fffaeb;border-radius:10px;padding:10px 12px;color:var(--sc-fg)}
.sc-bell p{margin:2px 0}
.sc-wrap{overflow:auto;max-width:100%;border:1px solid var(--sc-line);border-radius:9px;max-height:72vh;background:#fff}
table.sc-roster{border-collapse:separate;border-spacing:0;font-size:12px;font-variant-numeric:tabular-nums;color:var(--sc-cell)}
table.sc-roster th,table.sc-roster td{border-right:1px solid #e3e7ea;border-bottom:1px solid #e3e7ea;height:24px;min-width:30px;
 text-align:center;padding:0;position:relative;background:#fff}
table.sc-roster thead th{background:#f7f9fa;font-weight:600;font-size:11px;line-height:1.15;padding:3px 0;position:sticky;top:0;z-index:3;color:#38424a}
table.sc-roster th.nm{position:sticky;left:0;z-index:2;background:#f7f9fa;text-align:left;padding:0 8px;min-width:84px;font-weight:600;color:var(--sc-fg)}
table.sc-roster thead th.nm{z-index:4}
table.sc-roster th.nm small{font-weight:400;color:var(--sc-muted);font-size:10px;margin-left:3px}
table.sc-roster td{font-weight:700}
table.sc-roster td.tot{min-width:50px;background:#fafbfc}
table.sc-roster td.bad{color:var(--sc-err)}
table.sc-roster td.err::after{content:"";position:absolute;top:0;right:0;border-style:solid;border-width:0 8px 8px 0;border-color:transparent var(--sc-err) transparent transparent}
table.sc-roster td.adj::before{content:"✎";position:absolute;left:2px;top:-1px;font-size:9px;font-weight:400}
table.sc-roster td.call{box-shadow:inset 0 0 0 2px #0070C0}
table.sc-roster thead th.ev{box-shadow:inset 0 -3px 0 #d97706}
table.sc-roster td.past{opacity:.55}
table.sc-roster tr.me th.nm{background:#fff2a8}
table.sc-roster tr.me td{box-shadow:inset 0 0 0 999px rgba(255,214,0,.22)}
table.sc-roster tr.grp>*{border-top:2px solid #b9c2c9}
table.sc-roster tfoot th,table.sc-roster tfoot td{background:#f7f9fa;font-weight:600;color:#38424a}
table.sc-roster tfoot td.low{color:var(--sc-err);background:#fdeceb}
.sc-cal{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:5px;max-width:520px}
.sc-cal .wd{font-size:11px;text-align:center;color:var(--sc-muted);font-weight:600}
.sc-cal .d{aspect-ratio:1/1.05;border-radius:8px;border:1px solid #e3e7ea;display:flex;flex-direction:column;justify-content:space-between;
 padding:3px 5px;position:relative;background:#fff;color:var(--sc-cell);min-width:0}
.sc-cal .d small{font-size:10.5px;font-variant-numeric:tabular-nums}
.sc-cal .d b{font-size:17px;font-weight:700;text-align:center;line-height:1;padding-bottom:6px}
.sc-cal .d.past{opacity:.45}.sc-cal .d.today{border:2.5px solid #1f2328}.sc-cal .d.pick{outline:3px solid #0f6e66;outline-offset:1px}
.sc-cal .d.blank{visibility:hidden}.sc-cal .pen{position:absolute;right:4px;bottom:2px;font-size:11px}
.sc-legend{display:flex;flex-wrap:wrap;gap:6px 12px;font-size:12px;color:var(--sc-muted);align-items:center;margin:4px 0}
.sc-legend span{display:inline-flex;align-items:center;gap:5px}
table.sc-t{border-collapse:collapse;width:100%;font-size:13px;color:var(--sc-fg)}
table.sc-t th,table.sc-t td{border-bottom:1px solid var(--sc-line);padding:6px 8px;text-align:left}
table.sc-t th{font-size:12px;color:var(--sc-muted);font-weight:600;background:#f7f9fa}
table.sc-t tr.newerr td{background:#fff5f4}
.sc-sub{color:var(--sc-muted);font-size:12.5px}
</style>
"""


def inject_css() -> None:
    st.html(CSS)


def bg(code: str | None) -> str:
    if not code:
        return "#fff"
    return SHIFT_BG.get(code, OTHER_BG)


def chip(code: str | None) -> str:
    if not code:
        return '<span class="sc-sh empty">nghỉ</span>'
    return f'<span class="sc-sh" style="background:{bg(code)}">{escape(code)}</span>'


def pill(text: str, kind: str = "draft") -> str:
    return f'<span class="sc-pill {kind}">{escape(text)}</span>'


def assume(text: str = "giả định") -> str:
    return f'<span class="sc-assume" title="Quy tắc hoặc con số này nhóm tự đặt, khoa chưa xác nhận.">{escape(text)}</span>'


def status_pill(p: dm.Period) -> str:
    return pill("Đã chốt", "lock") if p.locked else pill("Nháp", "draft")


def html(s: str) -> None:
    st.html(s)


def kpis(items: list[tuple[str, str, str, str]]) -> None:
    """items: (nhãn, giá trị HTML, dòng nhỏ HTML, kiểu ok/warn/err/'')."""
    html('<div class="sc-kpis">' + "".join(
        f'<div class="sc-kpi {k}"><small>{a}</small><b>{b}</b><em>{c}</em></div>' for a, b, c, k in items) + "</div>")


def legend(codes=("D", "N", "AD", "CN", "P", "NB", "1/2", "16"), extra: str = "") -> None:
    html('<div class="sc-legend">' + "".join(f"<span>{chip(c)}{LABEL[c]}</span>" for c in codes)
         + "<span>Ô trống = nghỉ</span>" + extra + "</div>")


def diff_table(p: dm.Period, changes: list, new_err_cells: set | None = None) -> str:
    new_err_cells = new_err_cells or set()
    rows = "".join(
        f'<tr class="{"newerr" if (s, i) in new_err_cells else ""}"><td>{escape(s)}</td>'
        f"<td>{dm.wd(p.day(i))} {dm.ddmm(p.day(i))}</td><td>{chip(b)}</td><td>{chip(a)}</td></tr>"
        for s, i, b, a in changes)
    return f'<table class="sc-t"><thead><tr><th>Mã NV</th><th>Ngày</th><th>Trước</th><th>Sau</th></tr></thead><tbody>{rows}</tbody></table>'


def roster_html(doc: svc.RosterDoc, me: str | None = None, adjusted: set | None = None, errors=None,
                past_before: date | None = None, totals: bool = True) -> str:
    """Bảng lịch người × ngày, chỉ xem."""
    problem, _ = svc.check(doc)
    rs = svc.rs(doc)
    kind = {s.code: s for s in problem.staff}
    days = doc.days
    adjusted = adjusted or set()
    err_cells = {(v.staff, v.day) for v in (errors or []) if v.staff and v.day is not None}

    def col_bg(i: int) -> str:
        return HOL_BG if problem.is_holiday(i) else (SUN_BG if days[i].weekday() == 6 else "#fff")

    def head_cell(i: int, d) -> str:
        ev = problem.event(i)
        tip = f' title="Ngày sự kiện: cần {problem.need("D", i)}D, {problem.need("N", i)}N"' if ev else ""
        return (f'<th class="{"ev" if ev else ""}"{tip} style="background:{col_bg(i) if col_bg(i) != "#fff" else "#f7f9fa"}">'
                f'{d:%d}<br>{dm.wd(d)}</th>')

    head = "".join(head_cell(i, d) for i, d in enumerate(days))
    body, prev_block = [], None
    lo, hi = problem.hours_range()
    for r in doc.raw.rows:
        s = kind.get(r.code)
        tag = f"<small>c{s.tier}</small>" if s is not None and s.kind == INPATIENT and s.tier else ""
        cls_row = []
        if prev_block is not None and r.block != prev_block:
            cls_row.append("grp")
        if r.code == me:
            cls_row.append("me")
        prev_block = r.block
        cells, total = [], 0
        for i in range(len(days)):
            c = doc.grid.get((r.code, i))
            total += rs.hours_of(c)
            cls = []
            if (r.code, i) in err_cells:
                cls.append("err")
            if (r.code, i) in adjusted:
                cls.append("adj")
            if past_before and days[i] < past_before:
                cls.append("past")
            tip = ""
            if (r.code, i) in doc.called_in:
                cls.append("call")
                tip = ' title="Trực CN, bị gọi vào làm ca N"'
            cells.append(f'<td class="{" ".join(cls)}"{tip} style="background:{bg(c) if c else col_bg(i)}">'
                         f'{escape(c or "")}</td>')
        tot = ""
        if totals:
            bad = s is not None and s.kind == INPATIENT and not (lo <= total <= hi)
            tot = f'<td class="tot {"bad" if bad else ""}">{total}h</td>'
        body.append(f'<tr class="{" ".join(cls_row)}"><th class="nm">{escape(r.code)}{tag}</th>{"".join(cells)}{tot}</tr>')
    pool = [s.code for s in problem.staff if s.kind in (INPATIENT, RESERVE)]
    cn_need = int(rs["coverage"]["CN_per_day"])

    def count(c: str, i: int) -> int:
        if c == "CN":                        # người CN của ngày, kể cả người bị gọi vào làm N
            return sum(1 for code in pool if doc.grid.get((code, i)) == "CN" or (code, i) in doc.called_in)
        return sum(1 for code in pool if doc.grid.get((code, i)) == c and not (c == "N" and (code, i) in doc.called_in))

    foot = ""
    for c in ("D", "N", "CN"):
        tds = ""
        for i in range(len(days)):
            n, need = count(c, i), (cn_need if c == "CN" else problem.need(c, i))
            tds += f'<td class="{"low" if n < need else ""}" title="Cần {need}">{n}</td>'
        foot += f'<tr><th class="nm">Tổng {c}</th>{tds}{"<td></td>" if totals else ""}</tr>'
    return (f'<div class="sc-wrap"><table class="sc-roster"><thead><tr><th class="nm">Mã NV</th>{head}'
            f'{"<th>Tổng giờ</th>" if totals else ""}</tr></thead><tbody>{"".join(body)}</tbody>'
            f"<tfoot>{foot}</tfoot></table></div>")


def calendar_html(p: dm.Period, doc: svc.RosterDoc, staff: str, adjusted: set, pick: date | None) -> str:
    t = dm.today()
    out = "".join(f'<div class="wd">{w}</div>' for w in dm.WD)
    out += '<div class="d blank"></div>' * p.start.weekday()
    for i in range(p.n):
        d = p.day(i)
        c = doc.grid.get((staff, i))
        cls = ["d"] + (["past"] if d < t else []) + (["today"] if d == t else []) + (["pick"] if d == pick else [])
        pen = '<span class="pen">✎</span>' if (staff, i) in adjusted else ""
        out += (f'<div class="{" ".join(cls)}" style="background:{bg(c)}" title="{dm.wd(d)} {d:%d/%m}: {escape(c or "nghỉ")}">'
                f"<small>{d:%d/%m}</small>{pen}<b>{escape(c or '') or '&nbsp;'}</b></div>")
    return f'<div class="sc-cal">{out}</div>'


def flash(kind: str, text: str) -> None:
    """Thông báo hiện ở lần vẽ lại kế tiếp (sau st.rerun)."""
    st.session_state.setdefault("_flash", []).append((kind, text))


def show_flash() -> None:
    for kind, text in st.session_state.pop("_flash", []):
        icon = {"ok": "✅", "err": "⛔", "warn": "⚠️", "info": "ℹ️"}[kind]
        st.toast(text, icon=icon)


def guard(fn, *args, ok: str | None = None, **kw):
    """Gọi một thao tác; lỗi quyền hoặc lỗi nhập hiện thành thông báo dễ hiểu. Trả về kết quả hoặc None.
    Người khác vừa lưu cùng kỳ (Conflict): báo và tải lại trang để thấy bản mới."""
    try:
        res = fn(*args, **kw)
    except dm.Conflict as e:
        flash("warn", str(e))
        st.rerun()
    except dm.Denied as e:
        st.error(f"⛔ {e}")
        return None
    except dm.UserError as e:
        st.error(f"⛔ {e}")
        return None
    if ok:
        flash("ok", ok if isinstance(ok, str) else str(res))
    return res if res is not None else True


def confirm_box(errs, key: str, what: str = "Tôi đã xem lỗi trên và vẫn muốn áp dụng. Lý do sẽ ghi vào nhật ký sửa.") -> bool:
    """Hộp xác nhận khi thay đổi tạo lỗi quy tắc bắt buộc mới. Trả về True nếu đã tick."""
    if not errs:
        st.success("✅ Không có lỗi quy tắc bắt buộc mới.")
        return True
    with st.container(border=True):
        st.markdown(f":red[**Thay đổi này tạo {len(errs)} lỗi quy tắc bắt buộc mới**]")
        for v in errs[:6]:
            st.write("•", v.message)
        if len(errs) > 6:
            st.caption(f"… và {len(errs) - 6} lỗi khác")
        return st.checkbox(what, key=key)


def next_days(p: dm.Period) -> list[date]:
    t = dm.today()
    return [p.day(i) for i in range(p.n) if p.day(i) >= t]


def date_label(d: date) -> str:
    return f"{dm.wd(d)} {d:%d/%m}"


def days_between(a: date, b: date) -> list[date]:
    return [a + timedelta(days=k) for k in range((b - a).days + 1)]
