// Bảng lịch trực sửa trực tiếp như Excel, tô màu theo đúng quy tắc của file mẫu Khoa Sản.
// Chạy trong trình duyệt của máy này. Chỉnh sửa được gửi về Python (Streamlit ở 127.0.0.1)
// qua setStateValue("edits", ...); không gửi đi đâu khác.

// Màu và thứ tự ưu tiên như định dạng có điều kiện của file mẫu
const CF = { P: "#B4A7E5", CN: "#5BC0DE", SUN: "#70AD47", AD_IN: "#C6E0B4", SUB: "#F4B183" };
const LEAD_NAME = "#F8CBAD";
const STORE = (globalThis.__sc04RosterStore ||= new Map());   // doc_id -> trạng thái đang sửa

// ---------- Hàm thuần (kiểm thử được bằng Node) -------------------------------------------

export function normalizeCode(raw, codes) {
  let s = String(raw ?? "").trim().toUpperCase().replace(/\s+/g, "");
  if (s === "½" || s === "0.5" || s === "1/2AD") s = "1/2";
  if (s === "") return { ok: true, value: "" };
  return codes.includes(s) ? { ok: true, value: s } : { ok: false, value: s };
}

// Màu nền của một ô lịch: 4 quy tắc của file mẫu, rồi màu tô thêm, rồi màu cột ngày lễ, rồi màu "NV thay Lead".
// Ngày lễ là màu tô tay của cả cột trong file (không phải quy tắc), nên đứng sau AD nội trú như trong Excel.
export function cellColor({ value, sunday, inpatient, fill, holiday, subLeading }) {
  if (value === "P") return CF.P;
  if (value === "CN") return CF.CN;
  if (sunday) return CF.SUN;
  if (inpatient && value === "AD") return CF.AD_IN;
  if (fill) return "#" + fill;
  if (holiday) return "#" + holiday;
  if (subLeading) return CF.SUB;
  return "";
}

// Ô nguồn khi kéo điền: lặp lại mẫu của vùng nguồn (kể cả khi kéo lên trên hoặc sang trái)
export function fillSource(i, c, src) {
  const h = src.r1 - src.r0 + 1, w = src.c1 - src.c0 + 1;
  return [src.r0 + (((i - src.r0) % h) + h) % h, src.c0 + (((c - src.c0) % w) + w) % w];
}

// Vùng đích khi kéo góc vùng chọn tới ô (r, c): kéo theo chiều xa hơn (dọc hoặc ngang), như Excel
export function fillTarget(src, r, c) {
  const dr = r > src.r1 ? r - src.r1 : r < src.r0 ? r - src.r0 : 0;
  const dc = c > src.c1 ? c - src.c1 : c < src.c0 ? c - src.c0 : 0;
  if (!dr && !dc) return null;
  if (Math.abs(dr) >= Math.abs(dc)) return { r0: Math.min(src.r0, r), r1: Math.max(src.r1, r), c0: src.c0, c1: src.c1 };
  return { r0: src.r0, r1: src.r1, c0: Math.min(src.c0, c), c1: Math.max(src.c1, c) };
}

// Dán: một ô hoặc khối nhỏ hơn vùng chọn (vừa khít số lần) thì lặp kín vùng chọn; không thì dán từ góc trên trái
export function pasteTargets(clip, sel) {
  const h = clip.length, w = Math.max(...clip.map((l) => l.length));
  const sh = sel.r1 - sel.r0 + 1, sw = sel.c1 - sel.c0 + 1;
  const tile = (sh > h || sw > w) && sh % h === 0 && sw % w === 0;
  const out = [];
  const rows = tile ? sh : h, cols = tile ? sw : w;
  for (let dr = 0; dr < rows; dr++) {
    for (let dc = 0; dc < cols; dc++) {
      const line = clip[dr % h];
      const raw = line[dc % w];
      if (raw === undefined) continue;
      out.push({ i: sel.r0 + dr, c: sel.c0 + dc, raw });
    }
  }
  return out;
}

// Cột tổng của một dòng, như cột AJ–AO của file mẫu: 8h AD = số AD + số P
export function rowSummary(values, hours) {
  const s = { ad: 0, half: 0, d: 0, n: 0, s16: 0, total: 0 };
  for (const v of values) {
    if (v === "AD" || v === "P") s.ad++;
    else if (v === "1/2") s.half++;
    else if (v === "D") s.d++;
    else if (v === "N") s.n++;
    else if (v === "16") s.s16++;
    s.total += hours[v] || 0;
  }
  return s;
}

export function parseTSV(text) {
  const lines = String(text ?? "").replace(/\r/g, "").split("\n");
  if (lines.length && lines[lines.length - 1] === "") lines.pop();
  return lines.map((l) => l.split("\t"));
}

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// ---------- Bảng lịch ----------------------------------------------------------------------

class RosterGrid {
  constructor(host, data, setStateValue) {
    this.host = host;
    this.data = data;
    this.setStateValue = setStateValue;
    this.docId = data.doc_id;
    this.R = data.rows.length;
    this.D = data.days.length;
    this.base = {
      cells: data.cells.map((r) => r.slice()),
      pins: data.pins.map((r) => r.slice()),
      fills: data.fills.map((r) => r.map((f) => f || "")),
    };
    const saved = STORE.get(this.docId);
    this.cells = saved ? saved.cells : this.base.cells.map((r) => r.slice());
    this.pins = saved ? saved.pins : this.base.pins.map((r) => r.slice());
    this.fills = saved ? saved.fills : this.base.fills.map((r) => r.slice());
    this.undoStack = saved ? saved.undo : [];
    this.redoStack = saved ? saved.redo : [];
    this.n = saved ? saved.n : 0;
    this.act = { r: 0, c: 0 };
    this.anchor = { r: 0, c: 0 };
    this.editing = null;
    this.dragging = false;          // false / "cell" / "col" / "row"
    this.filling = null;            // đang kéo góc vùng chọn: { src, target }
    this.hl = [];                   // tiêu đề cột/dòng đang sáng theo vùng chọn
    const marks = data.marks || {};
    this.marks = { cells: marks.cells || {}, days: marks.days || {} };
    this.leadRows = [];
    this.subRows = [];
    data.rows.forEach((row, i) => {
      if (row.lead) this.leadRows.push(i);
      if (row.sub) this.subRows.push(i);
    });
    this.build();
    for (let c = 0; c < this.D; c++) this.refreshDay(c);
    for (let i = 0; i < this.R; i++) this.refreshRow(i);
    this.select(0, 0, false);
    this.updateStatus();
    if (saved) this.scheduleSync();          // dựng lại sau khi giao diện tải lại: gửi lại phần đã sửa
  }

  // ----- dựng giao diện -----
  build() {
    const d = this.data;
    const root = document.createElement("div");
    root.className = "rg";
    const codeBtns = d.codes.map((c) => {
      const bg = c === "P" ? CF.P : c === "CN" ? CF.CN : c === "AD" ? CF.AD_IN : "";
      return `<button type="button" data-code="${esc(c)}" title="Đặt mã ${esc(c)} cho các ô đang chọn"${bg ? ` style="background:${bg}"` : ""}>${esc(c)}</button>`;
    }).join("");
    const paint = (d.paint || []).map((p) =>
      `<button type="button" class="sw" data-fill="${esc(p.color)}" style="background:#${esc(p.color)}" title="Tô màu: ${esc(p.text)}"></button>`).join("");
    const notes = (d.notes || []).map((t) => `<div>${esc(t)}</div>`).join("");
    root.innerHTML = `
      <div class="rg-title">
        <div class="rg-dept">${esc(d.dept)}</div>
        <div class="rg-name">${esc(d.title)}</div>
        <div class="rg-notes">${notes}</div>
      </div>
      <div class="rg-toolbar">
        <span class="rg-tl">Mã ca:</span>${codeBtns}
        <button type="button" data-act="clear" title="Xóa ô đang chọn (phím Delete). Ô nội trú bị xóa sẽ giữ trống khi xếp lại.">Xóa ô</button>
        <button type="button" data-act="release" title="Xóa ô và để máy tự xếp ô này khi bấm Xếp lịch">Để máy xếp</button>
        <span class="rg-sep"></span>
        <span class="rg-tl">Tô màu ghi chú:</span>${paint}
        <button type="button" data-act="unfill" title="Bỏ màu tô thêm">Bỏ tô</button>
        <span class="rg-sep"></span>
        <button type="button" data-act="undo" title="Hoàn tác (Ctrl+Z)">↶ Hoàn tác</button>
        <button type="button" data-act="redo" title="Làm lại (Ctrl+Y)">↷ Làm lại</button>
      </div>
      <div class="rg-status"><span class="rg-where"></span><span class="rg-msg"></span></div>
      <div class="rg-scroll" tabindex="0">${this.tableHTML()}<input class="rg-input" type="text" autocomplete="off" spellcheck="false" maxlength="5"><div class="rg-fill" title="Kéo ô vuông này để điền tiếp (như Excel)"></div></div>
      <div class="rg-legend">${this.legendHTML()}</div>`;
    this.root = root;
    this.host.appendChild(root);
    this.scroll = root.querySelector(".rg-scroll");
    this.table = root.querySelector("table");
    this.input = root.querySelector(".rg-input");
    this.handle = root.querySelector(".rg-fill");
    this.whereEl = root.querySelector(".rg-where");
    this.msgEl = root.querySelector(".rg-msg");

    this.tds = Array.from({ length: this.R }, () => new Array(this.D));
    this.table.querySelectorAll("td.c").forEach((td) => {
      this.tds[+td.dataset.r][+td.dataset.c] = td;
    });
    this.rowSum = Array.from({ length: this.R }, (_, i) =>
      Array.from(this.table.querySelectorAll(`td.rs[data-r="${i}"]`)));
    this.daySum = {};
    this.table.querySelectorAll("td.ds").forEach((td) => {
      (this.daySum[td.dataset.k] ||= [])[+td.dataset.c] = td;
    });
    this.dayHead = Array.from(this.table.querySelectorAll("th.dn"));
    this.colHeads = Array.from({ length: this.D }, () => []);
    this.table.querySelectorAll("[data-ch]").forEach((el) => this.colHeads[+el.dataset.ch].push(el));
    this.rowHeads = Array.from({ length: this.R }, () => []);
    this.table.querySelectorAll("[data-rh]").forEach((el) => this.rowHeads[+el.dataset.rh].push(el));
    this.totalSum = Array.from(this.table.querySelectorAll("td.ts"));
    const r1h = this.table.querySelector("thead tr.r1").getBoundingClientRect().height || 23;
    this.table.querySelectorAll("thead tr.r2 th").forEach((th) => { th.style.top = `${r1h}px`; });

    this.on(this.table, "mousedown", (e) => this.onMouseDown(e));
    this.on(this.table, "mouseover", (e) => this.onMouseOver(e));
    this.on(this.table, "dblclick", (e) => this.onDblClick(e));
    this.on(this.scroll, "keydown", (e) => this.onKeyDown(e));
    this.on(this.scroll, "copy", (e) => this.onCopy(e));
    this.on(this.scroll, "cut", (e) => this.onCut(e));
    this.on(this.scroll, "paste", (e) => this.onPaste(e));
    this.on(this.handle, "mousedown", (e) => this.onFillStart(e));
    this.on(this.input, "keydown", (e) => this.onInputKey(e));
    this.on(this.input, "blur", () => {
      // Bấm ra ngoài bảng khi đang gõ: lưu nếu mã hợp lệ, không thì bỏ
      if (this.editing && !this.commitEdit(0, 0, true)) this.cancelEdit(false);
    });
    this.on(root.querySelector(".rg-toolbar"), "mousedown", (e) => e.preventDefault());  // giữ ô đang chọn
    this.on(root.querySelector(".rg-toolbar"), "click", (e) => this.onToolbar(e));
    // Rời bảng (sắp bấm nút Xếp lịch, Tải file…): gửi ngay phần vừa sửa, không chờ
    this.on(root, "mouseleave", () => this.flushSync());
    this.on(root, "focusout", (e) => { if (!root.contains(e.relatedTarget)) this.flushSync(); });
    this.mouseUp = () => {
      this.dragging = false;
      if (this.filling) this.onFillEnd();
    };
    window.addEventListener("mouseup", this.mouseUp);
  }

  on(el, ev, fn) { el.addEventListener(ev, fn); }

  tableHTML() {
    const d = this.data;
    const H = d.hist_days || [];
    const W = { tt: 30, blk: 86, code: 80, ttl: 54, day: 34, gap: 8, sum: 40, total: 54 };
    let cols = `<col style="width:${W.tt}px"><col style="width:${W.blk}px"><col style="width:${W.code}px"><col style="width:${W.ttl}px">`;
    cols += `<col style="width:${W.day}px">`.repeat(H.length + this.D);
    cols += `<col style="width:${W.gap}px">` + `<col style="width:${W.sum}px">`.repeat(5) + `<col style="width:${W.total}px">`;

    const sumHeads = ["8h AD", "4h 1/2AD", "12h D", "12h N", "16h", "Tổng số giờ"];
    let h1 = `<th class="st st0" rowspan="2">TT</th><th class="st st1" rowspan="2">Khối</th>` +
      `<th class="st st2" rowspan="2">Họ tên / Mã</th><th class="st st3" rowspan="2">Chức danh</th>`;
    let h2 = "";
    if (H.length) {
      h1 += H.map((x) => `<th class="hist" title="Lịch tháng trước (chỉ xem)">${esc(x.wd)}</th>`).join("");
      h2 += H.map((x) => `<th class="hist" title="Lịch tháng trước, ngày ${esc(x.date)}">${esc(x.n)}</th>`).join("");
    }
    d.days.forEach((x, c) => {
      const cls = x.sun ? " sun" : "";
      const hol = x.hol && !x.sun ? ` style="background-color:#${esc(x.hol)}"` : "";
      const tip = `${esc(x.wd)} ${esc(x.date)}${x.hol ? " · ngày lễ" : ""} · bấm để chọn cả cột`;
      h1 += `<th class="wd${cls}" data-ch="${c}"${hol} title="${tip}">${esc(x.wd)}</th>`;
      h2 += `<th class="dn${cls}" data-c="${c}" data-ch="${c}"${hol} title="${tip}">${esc(x.n)}</th>`;
    });
    h1 += `<th class="gap" rowspan="2"></th>` + sumHeads.map((t, j) =>
      `<th class="sh${j === 5 ? " tot" : ""}" rowspan="2">${esc(t).replace(" ", "<br>")}</th>`).join("");

    const sepRow = () => {
      let s = `<tr class="sep"><td class="st st0" colspan="4"></td>`;
      s += `<td></td>`.repeat(H.length);
      s += d.days.map((x) => `<td class="${x.sun ? "sun" : ""}"></td>`).join("");
      s += `<td></td>`.repeat(7) + `</tr>`;
      return s;
    };

    let body = sepRow();
    let prev = null;
    d.rows.forEach((row, i) => {
      if (prev !== null && row.block !== prev) body += sepRow();
      let tr = `<tr><td class="st st0 tt" data-rh="${i}">${i + 1}</td>`;
      if (row.block !== prev) {
        let span = 1;
        while (i + span < d.rows.length && d.rows[i + span].block === row.block) span++;
        tr += `<td class="st st1 blk" rowspan="${span}">${esc(row.block)}</td>`;
      }
      prev = row.block;
      const nf = row.name_fill ? `#${row.name_fill}` : row.lead ? LEAD_NAME : "";
      const nfs = nf ? ` style="background-color:${nf}"` : "";
      const tip = (row.tier ? `${row.code} · cọc ${row.tier} (mức kinh nghiệm trong tua, Lead = cọc 1)` : row.code) +
        " · bấm để chọn cả dòng";
      tr += `<td class="st st2 code" data-rh="${i}"${nfs} title="${esc(tip)}">${esc(row.code)}</td>` +
        `<td class="st st3 ttl" data-rh="${i}"${nfs} title="${esc(tip)}">${esc(row.title)}</td>`;
      if (H.length) {
        tr += (row.hist || []).map((v) => `<td class="hist">${esc(v || "")}</td>`).join("") +
          `<td class="hist"></td>`.repeat(Math.max(0, H.length - (row.hist || []).length));
      }
      for (let c = 0; c < this.D; c++) tr += `<td class="c" data-r="${i}" data-c="${c}"></td>`;
      tr += `<td class="gap"></td>`;
      for (let j = 0; j < 6; j++) tr += `<td class="rs${j === 5 ? " tot" : ""}" data-r="${i}"></td>`;
      body += tr + `</tr>`;
    });
    body += sepRow();

    const sums = [
      ["ad", "AD", d.leave.join(",")],
      ["d", "D", ""],
      ["n", "N", ""],
      ["total", "total", ""],
      ["cn", "CN (call N)", ""],
      ["present", "AD có mặt", "không tính người nghỉ"],
    ];
    sums.forEach(([k, label, sub]) => {
      let tr = `<tr class="sum"><td class="st st0 lbl" colspan="4"><b>${esc(label)}</b>${sub ? ` <span>${esc(sub)}</span>` : ""}</td>`;
      tr += `<td class="hist"></td>`.repeat(H.length);
      for (let c = 0; c < this.D; c++) tr += `<td class="ds" data-k="${k}" data-c="${c}"></td>`;
      tr += `<td class="gap"></td>`;
      for (let j = 0; j < 6; j++) tr += k === "total" ? `<td class="ts${j === 5 ? " tot" : ""}"></td>` : `<td></td>`;
      body += tr + `</tr>`;
    });

    return `<table class="rg-table"><colgroup>${cols}</colgroup>` +
      `<thead><tr class="r1">${h1}</tr><tr class="r2">${h2}</tr></thead><tbody>${body}</tbody></table>`;
  }

  legendHTML() {
    const chip = (color, text) => `<span class="lg"><i style="background:${color}"></i>${esc(text)}</span>`;
    const items = (this.data.legend || []).map((x) => chip("#" + x.color, x.text));
    items.push(`<span class="lg"><b class="t-auto">D</b> chữ xanh: ô máy xếp</span>`);
    items.push(`<span class="lg"><b>D</b> chữ đen: ô bạn nhập hoặc có sẵn trong file (giữ nguyên khi xếp lại)</span>`);
    items.push(`<span class="lg"><b class="t-kept">·</b> ô bạn đã xóa: giữ trống khi xếp lại</span>`);
    items.push(`<span class="lg"><i class="err-chip"></i>lỗi quy tắc bắt buộc (rê chuột để xem)</span>`);
    return items.join("") +
      `<div class="rg-help">Bấm chọn ô rồi gõ mã ca (AD, D, N, CN, P…) và Enter, như Excel. Kéo chuột hoặc giữ Shift để chọn nhiều ô; ` +
      `bấm tiêu đề ngày để chọn cả cột, bấm mã nhân viên để chọn cả dòng (Ctrl+Space / Shift+Space). ` +
      `Kéo ô vuông nhỏ ở góc vùng chọn để điền tiếp. Delete để xóa, Ctrl+Z / Ctrl+Y hoàn tác / làm lại, ` +
      `Ctrl+X / Ctrl+C / Ctrl+V để cắt, chép, dán (dán được từ Excel; dán 1 ô vào vùng chọn thì điền cả vùng).</div>`;
  }

  destroy() {
    window.removeEventListener("mouseup", this.mouseUp);
    clearTimeout(this.syncTimer);
    clearTimeout(this.msgTimer);
    this.root.remove();
  }

  // ----- tô màu và tổng hợp -----
  subLeading(i, c) {
    const v = this.cells[i][c];
    if (v !== "D" && v !== "N") return false;
    return !this.leadRows.some((j) => this.cells[j][c] === v);
  }

  paintCell(i, c) {
    const td = this.tds[i][c];
    const row = this.data.rows[i];
    const day = this.data.days[c];
    const v = this.cells[i][c];
    const pin = this.pins[i][c];
    const bg = cellColor({
      value: v, sunday: day.sun, inpatient: row.kind === "noi_tru",
      fill: this.fills[i][c], holiday: day.hol, subLeading: row.sub && this.subLeading(i, c),
    });
    td.style.backgroundColor = bg;
    const schedulable = row.kind !== "co_dinh";
    td.textContent = v || (pin && schedulable ? "·" : "");
    td.classList.toggle("auto", !!v && !pin);
    td.classList.toggle("kept", !v && !!pin && schedulable);
    const err = this.marks.cells[`${i}|${c}`];
    td.classList.toggle("err", !!err);
    let tip = `${row.code}${row.tier ? ` (cọc ${row.tier})` : ""} · ${day.wd} ${day.date}${day.hol ? " · ngày lễ" : ""}`;
    if (v) tip += ` · ${v}${pin ? "" : " (máy xếp)"}`;
    else if (pin && schedulable) tip += " · giữ trống khi xếp lại";
    if (err) tip += `\n⚠ ${err}`;
    td.title = tip;
  }

  refreshDay(c) {
    for (let i = 0; i < this.R; i++) this.paintCell(i, c);
    this.refreshDaySum(c);
  }

  refreshCell(i, c) {
    this.paintCell(i, c);
    for (const j of this.subRows) if (j !== i) this.paintCell(j, c);
    this.refreshDaySum(c);
  }

  refreshDaySum(c) {
    const d = this.data;
    const called = new Set(d.called || []);           // ô CN bị gọi vào làm N: là người CN, không thuộc tua N
    let ad = 0, dd = 0, nn = 0, cn = 0, present = 0;
    for (let i = 0; i < this.R; i++) {
      const v = this.cells[i][c];
      if (!v) continue;
      const isCall = v === "N" && called.has(`${i}|${c}`);
      if (v === "AD" || d.leave.includes(v)) ad++;
      if (v === "D") dd++;
      if (v === "N" && !isCall) nn++;
      if ((v === "CN" || isCall) && d.rows[i].kind === "noi_tru") cn++;
      if (d.count_codes.includes(v)) present++;
    }
    const cov = (d.coverage_days && d.coverage_days[c]) || d.coverage;
    const set = (k, val, cls, tip) => {
      const td = this.daySum[k] && this.daySum[k][c];
      if (!td) return;
      td.textContent = String(val);
      td.classList.remove("bad", "warn");
      if (cls) td.classList.add(cls);
      td.title = tip || "";
    };
    set("ad", ad, "", "");
    set("d", dd, dd !== cov.D ? "bad" : "", dd !== cov.D ? `Cần ${cov.D} người tua D` : "");
    set("n", nn, nn !== cov.N ? "bad" : "", nn !== cov.N ? `Cần ${cov.N} người tua N` : "");
    set("total", ad + dd + nn, "", "");
    set("cn", cn, cn !== cov.CN ? "bad" : "", cn !== cov.CN ? `Cần ${cov.CN} người CN` : "");
    const rng = d.ad_range[c];
    const off = rng && (present < rng[0] || present > rng[1]);
    set("present", present, off ? "warn" : "", rng ? `Mong muốn ${rng[0]}–${rng[1]} người có mặt làm AD` : "");
    const head = this.dayHead[c];
    const derr = this.marks.days[String(c)];
    head.classList.toggle("err", !!derr);
    head.title = `${d.days[c].wd} ${d.days[c].date}${d.days[c].hol ? " · ngày lễ" : ""}` +
      `${d.days[c].ev ? ` · ngày sự kiện: ${d.days[c].ev}` : ""} · bấm để chọn cả cột` + (derr ? `\n⚠ ${derr}` : "");
    head.classList.toggle("ev", !!d.days[c].ev);
  }

  refreshRow(i) {
    const s = rowSummary(this.cells[i], this.data.hours);
    const tds = this.rowSum[i];
    const vals = [s.ad, s.half, s.d, s.n, s.s16, s.total];
    vals.forEach((v, j) => { tds[j].textContent = v ? String(v) : "•"; });
    const row = this.data.rows[i];
    const over = row.kind === "noi_tru" && (s.total < this.data.hours_range[0] || s.total > this.data.hours_range[1]);
    tds[5].classList.toggle("warn", over);
    tds[5].title = row.kind === "noi_tru" ? `Cho phép ${this.data.hours_range[0]}–${this.data.hours_range[1]}h` : "";
    this.refreshTotals();
  }

  refreshTotals() {
    if (!this.totalSum.length) return;
    const t = [0, 0, 0, 0, 0, 0];
    for (let i = 0; i < this.R; i++) {
      const s = rowSummary(this.cells[i], this.data.hours);
      [s.ad, s.half, s.d, s.n, s.s16, s.total].forEach((v, j) => { t[j] += v; });
    }
    this.totalSum.forEach((td, j) => { td.textContent = String(t[j]); });
  }

  updateMarks(marks) {
    this.marks = { cells: marks.cells || {}, days: marks.days || {} };
    if (!this.tds) return;
    for (let c = 0; c < this.D; c++) this.refreshDay(c);
  }

  // ----- chọn ô -----
  inSel(i, c) {
    const r0 = Math.min(this.anchor.r, this.act.r), r1 = Math.max(this.anchor.r, this.act.r);
    const c0 = Math.min(this.anchor.c, this.act.c), c1 = Math.max(this.anchor.c, this.act.c);
    return i >= r0 && i <= r1 && c >= c0 && c <= c1;
  }

  selCells() {
    const out = [];
    const r0 = Math.min(this.anchor.r, this.act.r), r1 = Math.max(this.anchor.r, this.act.r);
    const c0 = Math.min(this.anchor.c, this.act.c), c1 = Math.max(this.anchor.c, this.act.c);
    for (let i = r0; i <= r1; i++) for (let c = c0; c <= c1; c++) out.push([i, c]);
    return out;
  }

  selRect() {
    return {
      r0: Math.min(this.anchor.r, this.act.r), r1: Math.max(this.anchor.r, this.act.r),
      c0: Math.min(this.anchor.c, this.act.c), c1: Math.max(this.anchor.c, this.act.c),
    };
  }

  select(r, c, extend) {
    r = Math.max(0, Math.min(this.R - 1, r));
    c = Math.max(0, Math.min(this.D - 1, c));
    (this.selected || []).forEach((td) => td.classList.remove("sel", "act"));
    this.act = { r, c };
    if (!extend) this.anchor = { r, c };
    this.selected = this.selCells().map(([i, k]) => this.tds[i][k]);
    this.selected.forEach((td) => td.classList.add("sel"));
    this.tds[r][c].classList.add("act");
    this.highlightHeads();
    this.placeHandle();
    this.updateStatus();
  }

  // Chọn cả cột (bấm tiêu đề ngày) hoặc cả dòng (bấm mã nhân viên), như Excel
  selectCols(cFrom, cTo) {
    this.anchor = { r: this.R - 1, c: Math.max(0, Math.min(this.D - 1, cFrom)) };
    this.select(0, cTo, true);
  }

  selectRows(rFrom, rTo) {
    this.anchor = { r: Math.max(0, Math.min(this.R - 1, rFrom)), c: this.D - 1 };
    this.select(rTo, 0, true);
  }

  highlightHeads() {
    this.hl.forEach((el) => el.classList.remove("hsel"));
    this.hl = [];
    const s = this.selRect();
    for (let c = s.c0; c <= s.c1; c++) this.hl.push(...this.colHeads[c]);
    for (let i = s.r0; i <= s.r1; i++) this.hl.push(...this.rowHeads[i]);
    this.hl.forEach((el) => el.classList.add("hsel"));
  }

  // Ô vuông nhỏ ở góc dưới phải vùng chọn: kéo để điền tiếp
  placeHandle() {
    const h = this.handle;
    if (!h) return;
    const s = this.selRect();
    const b = this.tds[s.r1][s.c1].getBoundingClientRect();
    if (this.editing || !b.width) { h.style.display = "none"; return; }
    const sc = this.scroll.getBoundingClientRect();
    h.style.left = `${b.right - sc.left + this.scroll.scrollLeft - 5}px`;
    h.style.top = `${b.bottom - sc.top + this.scroll.scrollTop - 5}px`;
    h.style.display = "block";
  }

  ensureVisible(td) {
    const s = this.scroll;
    const b = s.getBoundingClientRect();
    const r = td.getBoundingClientRect();
    const stickyW = this.table.querySelector("thead th.st3").getBoundingClientRect().right - b.left;
    const headH = this.table.querySelector("thead").getBoundingClientRect().bottom - b.top;
    if (r.left < b.left + stickyW) s.scrollLeft -= b.left + stickyW - r.left;
    else if (r.right > b.left + s.clientWidth) s.scrollLeft += r.right - (b.left + s.clientWidth);
    if (r.top < b.top + headH) s.scrollTop -= b.top + headH - r.top;
    else if (r.bottom > b.top + s.clientHeight) s.scrollTop += r.bottom - (b.top + s.clientHeight);
  }

  move(dr, dc, extend) {
    this.select(this.act.r + dr, this.act.c + dc, extend);
    this.ensureVisible(this.tds[this.act.r][this.act.c]);
  }

  focusGrid() {
    try { this.scroll.focus({ preventScroll: true }); } catch { this.scroll.focus(); }
  }

  // ----- chuột -----
  cellOf(e) {
    const td = e.target.closest ? e.target.closest("td.c") : null;
    return td && this.table.contains(td) ? [+td.dataset.r, +td.dataset.c] : null;
  }

  onMouseDown(e) {
    if (e.button !== 0) return;
    const head = e.target.closest ? e.target.closest("[data-ch],[data-rh]") : null;
    if (head && this.table.contains(head)) {
      e.preventDefault();
      if (this.editing && !this.commitEdit(0, 0)) return;
      if (head.dataset.ch !== undefined) {
        const c = +head.dataset.ch;
        this.selectCols(e.shiftKey ? this.anchor.c : c, c);
        this.dragging = "col";
      } else {
        const r = +head.dataset.rh;
        this.selectRows(e.shiftKey ? this.anchor.r : r, r);
        this.dragging = "row";
      }
      this.focusGrid();
      return;
    }
    const hit = this.cellOf(e);
    if (!hit) return;
    e.preventDefault();
    if (this.editing && !this.commitEdit(0, 0)) return;
    this.select(hit[0], hit[1], e.shiftKey);
    this.dragging = "cell";
    this.focusGrid();
  }

  onMouseOver(e) {
    if (this.filling) {
      const hit = this.cellOf(e);
      if (hit) this.showFill(fillTarget(this.filling.src, hit[0], hit[1]));
      return;
    }
    if (!this.dragging) return;
    if (this.dragging === "col" || this.dragging === "row") {
      const col = this.dragging === "col";
      const el = e.target.closest ? e.target.closest(col ? "[data-ch],td.c" : "[data-rh],td.c") : null;
      if (!el || !this.table.contains(el)) return;
      if (col) {
        const c = el.dataset.ch !== undefined ? +el.dataset.ch : +el.dataset.c;
        if (c !== this.act.c) this.select(0, c, true);
      } else {
        const r = el.dataset.rh !== undefined ? +el.dataset.rh : +el.dataset.r;
        if (r !== this.act.r) this.select(r, 0, true);
      }
      return;
    }
    const hit = this.cellOf(e);
    if (hit && (hit[0] !== this.act.r || hit[1] !== this.act.c)) this.select(hit[0], hit[1], true);
  }

  // ----- kéo góc vùng chọn để điền tiếp -----
  onFillStart(e) {
    if (e.button !== 0) return;
    e.preventDefault();
    e.stopPropagation();
    if (this.editing && !this.commitEdit(0, 0)) return;
    this.filling = { src: this.selRect(), target: null };
    this.root.classList.add("filling");
  }

  showFill(target) {
    (this.fillShown || []).forEach((td) => td.classList.remove("fl"));
    this.fillShown = [];
    if (!this.filling) return;
    this.filling.target = target;
    if (!target) return;
    const s = this.filling.src;
    for (let i = target.r0; i <= target.r1; i++) {
      for (let c = target.c0; c <= target.c1; c++) {
        if (i >= s.r0 && i <= s.r1 && c >= s.c0 && c <= s.c1) continue;
        this.tds[i][c].classList.add("fl");
        this.fillShown.push(this.tds[i][c]);
      }
    }
    this.flash(`Thả chuột để điền ${this.fillShown.length} ô`);
  }

  onFillEnd() {
    const { src, target } = this.filling;
    this.showFill(null);
    this.filling = null;
    this.root.classList.remove("filling");
    if (!target) return;
    const changes = [];
    for (let i = target.r0; i <= target.r1; i++) {
      for (let c = target.c0; c <= target.c1; c++) {
        if (i >= src.r0 && i <= src.r1 && c >= src.c0 && c <= src.c1) continue;
        const [si, sc] = fillSource(i, c, src);
        const v = this.cells[si][sc];
        changes.push({ i, c, v, p: v ? 1 : this.pins[si][sc], f: this.fills[si][sc] });
      }
    }
    this.anchor = { r: target.r0, c: target.c0 };
    this.select(target.r1, target.c1, true);
    this.apply(changes, "Kéo điền");
    this.focusGrid();
  }

  onDblClick(e) {
    const hit = this.cellOf(e);
    if (!hit) return;
    this.select(hit[0], hit[1], false);
    this.startEdit(null);
  }

  // ----- bàn phím -----
  onKeyDown(e) {
    if (this.editing || e.target === this.input) return;
    const k = e.key;
    const ctrl = e.ctrlKey || e.metaKey;
    if (ctrl && (k === "z" || k === "Z")) { e.preventDefault(); e.shiftKey ? this.redo() : this.undo(); return; }
    if (ctrl && (k === "y" || k === "Y")) { e.preventDefault(); this.redo(); return; }
    if (ctrl && (k === "a" || k === "A")) {
      e.preventDefault();
      this.anchor = { r: 0, c: 0 };
      this.select(this.R - 1, this.D - 1, true);
      return;
    }
    if (k === " " && ctrl && !e.shiftKey) { e.preventDefault(); this.selectCols(this.act.c, this.act.c); return; }
    if (k === " " && e.shiftKey && !ctrl) { e.preventDefault(); this.selectRows(this.act.r, this.act.r); return; }
    if (ctrl || e.altKey) return;           // để trình duyệt xử lý chép/dán
    switch (k) {
      case "ArrowUp": this.move(-1, 0, e.shiftKey); break;
      case "ArrowDown": this.move(1, 0, e.shiftKey); break;
      case "ArrowLeft": this.move(0, -1, e.shiftKey); break;
      case "ArrowRight": this.move(0, 1, e.shiftKey); break;
      case "Tab": this.move(0, e.shiftKey ? -1 : 1, false); break;
      case "Enter": this.move(e.shiftKey ? -1 : 1, 0, false); break;
      case "Delete":
      case "Backspace": this.applyToSelection({ value: "", pin: 1 }, "Xóa ô"); break;
      case "F2": this.startEdit(null); break;
      case "Escape": this.select(this.act.r, this.act.c, false); break;
      default:
        if (k.length === 1) { e.preventDefault(); this.startEdit(k); }
        return;
    }
    e.preventDefault();
  }

  startEdit(initial) {
    const { r, c } = this.act;
    const td = this.tds[r][c];
    this.ensureVisible(td);
    const s = this.scroll.getBoundingClientRect();
    const b = td.getBoundingClientRect();
    const inp = this.input;
    inp.style.left = `${b.left - s.left + this.scroll.scrollLeft}px`;
    inp.style.top = `${b.top - s.top + this.scroll.scrollTop}px`;
    inp.style.width = `${Math.max(b.width, 44)}px`;
    inp.style.height = `${b.height}px`;
    inp.value = initial === null ? (this.cells[r][c] || "") : initial;
    inp.classList.remove("bad");
    inp.style.display = "block";
    this.editing = { r, c, typed: initial !== null };
    this.handle.style.display = "none";
    inp.focus({ preventScroll: true });
    if (initial === null) inp.select();
    else inp.setSelectionRange(inp.value.length, inp.value.length);
  }

  onInputKey(e) {
    if (!this.editing) return;
    const k = e.key;
    if (k === "Escape") { e.preventDefault(); this.cancelEdit(); return; }
    if (k === "Enter") { e.preventDefault(); this.commitEdit(e.shiftKey ? -1 : 1, 0); return; }
    if (k === "Tab") { e.preventDefault(); this.commitEdit(0, e.shiftKey ? -1 : 1); return; }
    if (k === "ArrowUp" || k === "ArrowDown") { e.preventDefault(); this.commitEdit(k === "ArrowUp" ? -1 : 1, 0); return; }
    if ((k === "ArrowLeft" || k === "ArrowRight") && this.editing.typed) {
      e.preventDefault();
      this.commitEdit(0, k === "ArrowLeft" ? -1 : 1);
    }
  }

  commitEdit(dr, dc, fromBlur = false) {
    const ed = this.editing;
    if (!ed) return true;
    const res = normalizeCode(this.input.value, this.data.codes);
    if (!res.ok) {
      this.input.classList.add("bad");
      this.flash(`Mã "${res.value}" không có trong danh sách: ${this.data.codes.join(", ")}.` +
        (fromBlur ? " Đã bỏ, ô giữ nguyên." : " Sửa lại hoặc bấm Esc."), true);
      if (!fromBlur) setTimeout(() => { if (this.editing === ed) this.input.focus({ preventScroll: true }); }, 0);
      return false;
    }
    this.editing = null;
    this.input.style.display = "none";
    this.placeHandle();
    const cur = this.cells[ed.r][ed.c];
    if (res.value !== cur || !this.pins[ed.r][ed.c]) {
      this.apply([{ i: ed.r, c: ed.c, v: res.value, p: 1 }], res.value ? `Nhập ${res.value}` : "Xóa ô");
    }
    if (!fromBlur) this.focusGrid();
    if (dr || dc) this.move(dr, dc, false);
    return true;
  }

  cancelEdit(refocus = true) {
    this.editing = null;
    this.input.style.display = "none";
    this.placeHandle();
    if (refocus) this.focusGrid();
  }

  // ----- chép, dán -----
  onCopy(e) {
    if (this.editing) return;
    const r0 = Math.min(this.anchor.r, this.act.r), r1 = Math.max(this.anchor.r, this.act.r);
    const c0 = Math.min(this.anchor.c, this.act.c), c1 = Math.max(this.anchor.c, this.act.c);
    const lines = [];
    for (let i = r0; i <= r1; i++) lines.push(this.cells[i].slice(c0, c1 + 1).join("\t"));
    e.clipboardData.setData("text/plain", lines.join("\n"));
    e.preventDefault();
    this.flash(`Đã chép ${(r1 - r0 + 1) * (c1 - c0 + 1)} ô`);
  }

  onCut(e) {
    if (this.editing) return;
    this.onCopy(e);
    this.applyToSelection({ value: "", pin: 1 }, "Cắt");
  }

  onPaste(e) {
    if (this.editing) return;
    const text = e.clipboardData ? e.clipboardData.getData("text/plain") : "";
    e.preventDefault();
    const clip = parseTSV(text);
    if (!clip.length) return;
    const changes = [];
    let bad = 0;
    for (const t of pasteTargets(clip, this.selRect())) {
      if (t.i >= this.R || t.c >= this.D) continue;
      const res = normalizeCode(t.raw, this.data.codes);
      if (!res.ok) { bad++; continue; }
      changes.push({ i: t.i, c: t.c, v: res.value, p: 1 });
    }
    if (changes.length) {
      const s = this.selRect();
      this.anchor = { r: s.r0, c: s.c0 };          // chọn đúng vùng vừa dán, như Excel
      this.select(Math.max(...changes.map((x) => x.i)), Math.max(...changes.map((x) => x.c)), true);
      this.apply(changes, `Dán ${changes.length} ô`);
    }
    if (bad) this.flash(`Bỏ qua ${bad} ô có mã không hợp lệ`, true);
  }

  // ----- thanh công cụ -----
  onToolbar(e) {
    const b = e.target.closest("button");
    if (!b) return;
    if (this.editing && !this.commitEdit(0, 0)) return;
    if (b.dataset.code) this.applyToSelection({ value: b.dataset.code, pin: 1 }, `Đặt ${b.dataset.code}`);
    else if (b.dataset.fill) this.applyToSelection({ fill: b.dataset.fill }, "Tô màu");
    else if (b.dataset.act === "clear") this.applyToSelection({ value: "", pin: 1 }, "Xóa ô");
    else if (b.dataset.act === "release") this.applyToSelection({ value: "", pin: 0 }, "Để máy xếp");
    else if (b.dataset.act === "unfill") this.applyToSelection({ fill: "" }, "Bỏ tô");
    else if (b.dataset.act === "undo") this.undo();
    else if (b.dataset.act === "redo") this.redo();
    this.focusGrid();
  }

  applyToSelection(op, label) {
    const changes = this.selCells().map(([i, c]) => ({ i, c, ...("value" in op ? { v: op.value, p: op.pin } : {}), ...("fill" in op ? { f: op.fill } : {}) }));
    this.apply(changes, label);
  }

  // ----- thay đổi, hoàn tác -----
  apply(changes, label) {
    const entry = [];
    for (const ch of changes) {
      const { i, c } = ch;
      const before = { v: this.cells[i][c], p: this.pins[i][c], f: this.fills[i][c] };
      const after = {
        v: "v" in ch ? ch.v : before.v,
        p: "p" in ch ? ch.p : before.p,
        f: "f" in ch ? ch.f : before.f,
      };
      if (after.v === before.v && after.p === before.p && after.f === before.f) continue;
      entry.push({ i, c, before, after });
    }
    if (!entry.length) return;
    this.undoStack.push({ label, entry });
    if (this.undoStack.length > 200) this.undoStack.shift();
    this.redoStack = [];
    this.setValues(entry, "after");
    this.flash(`${label}: ${entry.length} ô`);
  }

  setValues(entry, which) {
    const days = new Set(), rows = new Set();
    for (const e of entry) {
      const s = e[which];
      this.cells[e.i][e.c] = s.v;
      this.pins[e.i][e.c] = s.p;
      this.fills[e.i][e.c] = s.f;
      days.add(e.c);
      rows.add(e.i);
    }
    if (entry.length === 1) this.refreshCell(entry[0].i, entry[0].c);
    else days.forEach((c) => this.refreshDay(c));
    rows.forEach((i) => this.refreshRow(i));
    this.select(this.act.r, this.act.c, true);
    this.scheduleSync();
  }

  undo() {
    const top = this.undoStack.pop();
    if (!top) { this.flash("Không còn gì để hoàn tác"); return; }
    this.redoStack.push(top);
    this.setValues(top.entry, "before");
    this.flash(`Hoàn tác: ${top.label}`);
  }

  redo() {
    const top = this.redoStack.pop();
    if (!top) { this.flash("Không còn gì để làm lại"); return; }
    this.undoStack.push(top);
    this.setValues(top.entry, "after");
    this.flash(`Làm lại: ${top.label}`);
  }

  // ----- gửi về Python -----
  diff() {
    const cells = {}, fills = {};
    for (let i = 0; i < this.R; i++) {
      for (let c = 0; c < this.D; c++) {
        const key = `${i}|${c}`;
        if (this.cells[i][c] !== this.base.cells[i][c] || this.pins[i][c] !== this.base.pins[i][c]) {
          cells[key] = [this.cells[i][c], this.pins[i][c]];
        }
        if ((this.fills[i][c] || "") !== (this.base.fills[i][c] || "")) fills[key] = this.fills[i][c] || "";
      }
    }
    return { cells, fills };
  }

  scheduleSync() {
    STORE.set(this.docId, { cells: this.cells, pins: this.pins, fills: this.fills,
      undo: this.undoStack, redo: this.redoStack, n: this.n });
    if (STORE.size > 6) STORE.delete(STORE.keys().next().value);
    clearTimeout(this.syncTimer);
    this.syncPending = true;
    this.syncTimer = setTimeout(() => this.sync(), 350);
    this.updateStatus();
  }

  flushSync() {
    if (this.syncPending) this.sync();
  }

  sync() {
    clearTimeout(this.syncTimer);
    this.syncPending = false;
    const { cells, fills } = this.diff();
    this.n += 1;
    const saved = STORE.get(this.docId);
    if (saved) saved.n = this.n;
    this.setStateValue("edits", { cells, fills, n: this.n });
  }

  // ----- dòng trạng thái -----
  updateStatus() {
    const { r, c } = this.act;
    const row = this.data.rows[r], day = this.data.days[c];
    if (!row || !day) return;
    const v = this.cells[r][c];
    const s = this.selRect();
    const n = (s.r1 - s.r0 + 1) * (s.c1 - s.c0 + 1);
    const what = s.r0 === 0 && s.r1 === this.R - 1 && s.c0 === s.c1 ? ` (cả cột ngày ${this.data.days[s.c0].date})`
      : s.c0 === 0 && s.c1 === this.D - 1 && s.r0 === s.r1 ? ` (cả dòng ${this.data.rows[s.r0].code})`
        : n > 1 ? ` (đang chọn ${n} ô)` : "";
    this.whereEl.textContent = `Ô đang chọn: ${row.code}${row.tier ? ` (cọc ${row.tier})` : ""} · ` +
      `${day.wd} ${day.date}${day.hol ? " · ngày lễ" : ""}${v ? ` · ${v}` : ""}${what}`;
  }

  flash(text, bad = false) {
    this.msgEl.textContent = text;
    this.msgEl.classList.toggle("bad", bad);
    clearTimeout(this.msgTimer);
    this.msgTimer = setTimeout(() => { this.msgEl.textContent = ""; }, bad ? 6000 : 2500);
  }
}

export default function (component) {
  const { data, parentElement, setStateValue } = component;
  if (!data || !Array.isArray(data.rows) || !data.rows.length || !data.days.length) return undefined;
  let app = parentElement.__sc04RosterApp;
  if (app && app.docId === data.doc_id) {
    app.setStateValue = setStateValue;           // cùng lịch: chỉ cập nhật đánh dấu lỗi, giữ chỗ cuộn và phần đang sửa
    app.data.marks = data.marks;
    app.updateMarks(data.marks || {});
  } else {
    if (app) app.destroy();
    app = new RosterGrid(parentElement, data, setStateValue);
    parentElement.__sc04RosterApp = app;
  }
  // Chỉ dọn khi bảng thật sự bị gỡ khỏi trang (không dọn khi chỉ vẽ lại vì dữ liệu đổi)
  const hostEl = parentElement.host || parentElement;
  return () => {
    setTimeout(() => {
      if (!hostEl.isConnected && parentElement.__sc04RosterApp === app) {
        app.destroy();
        parentElement.__sc04RosterApp = null;
      }
    }, 0);
  };
}
