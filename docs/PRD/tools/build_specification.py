"""Build the SC-04 Word draft from the two Markdown sources and PlantUML output."""

import hashlib
import json
import math
import re
import sys
import tempfile
from pathlib import Path

DEPS = Path(tempfile.gettempdir()) / "sc04-word-deps"
if DEPS.is_dir():
    sys.path.insert(0, str(DEPS))

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION_START
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.opc.packuri import PackURI
from docx.opc.part import Part
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from markdown_it import MarkdownIt
from PIL import Image

BASE = Path(__file__).resolve().parents[1]
REVIEW = BASE / "word-review"
SOURCES = (
    ("01-Đặc tả yêu cầu (SRS).md", "PHẦN I. ĐẶC TẢ YÊU CẦU PHẦN MỀM (SRS)"),
    ("02-Thiết kế phần mềm (SDD).md", "PHẦN II. THIẾT KẾ PHẦN MỀM (SDD)"),
)
TITLE = "Tài liệu đặc tả và thiết kế SC-04"
PROJECT = "Hệ thống hỗ trợ xếp lịch trực"
DATE = "27/11/2026"
VERSION = "1.1"
PARSER = MarkdownIt("commonmark").enable("table")


def element(name, **attrs):
    node = OxmlElement(name)
    for key, value in attrs.items():
        node.set(qn("w:" + key), str(value))
    return node


def font(style, size, bold=False):
    style.font.name = "Times New Roman"
    style.font.size = Pt(size)
    style.font.color.rgb = RGBColor(0, 0, 0)
    style.font.bold = bold
    props = style.element.get_or_add_rPr()
    fonts = props.find(qn("w:rFonts"))
    for attr in tuple(fonts.attrib):
        if attr.lower().endswith("theme"):
            del fonts.attrib[attr]
    for key in ("ascii", "hAnsi", "eastAsia", "cs"):
        fonts.set(qn("w:" + key), "Times New Roman")
    props.append(element("w:lang", val="vi-VN"))


def page(section, landscape=False):
    section.orientation = WD_ORIENT.LANDSCAPE if landscape else WD_ORIENT.PORTRAIT
    section.page_width, section.page_height = (Cm(29.7), Cm(21)) if landscape else (Cm(21), Cm(29.7))
    section.top_margin = section.bottom_margin = Cm(2)
    section.left_margin, section.right_margin = Cm(3), Cm(2)
    section.header_distance = section.footer_distance = Cm(1)
    section.different_first_page_header_footer = False


def make_document():
    doc = Document()
    props = doc.core_properties
    props.title, props.subject, props.author = TITLE, PROJECT, "Nhóm SC-04"
    props.language = "vi-VN"
    page(doc.sections[0])
    normal = doc.styles["Normal"]
    font(normal, 13)
    pf = normal.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf.first_line_indent = Cm(1)
    pf.line_spacing = 1.1
    pf.space_after = Pt(6)
    pf.widow_control = True

    for level in range(1, 10):
        style = doc.styles[f"Heading {level}"]
        font(style, 14 if level <= 2 else 13, True)
        pf = style.paragraph_format
        pf.first_line_indent = Cm(0)
        pf.space_before = Pt(10 if level <= 2 else 7)
        pf.space_after = Pt(6)
        pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf.keep_with_next = True
        pf.keep_together = True

    for name, size, bold, alignment, spacing in (
        ("Bia", 15, True, WD_ALIGN_PARAGRAPH.CENTER, 10),
        ("Thong tin bia", 13, False, WD_ALIGN_PARAGRAPH.CENTER, 8),
        ("Tieu de dau muc", 14, True, WD_ALIGN_PARAGRAPH.CENTER, 12),
        ("Noi dung bang", 13, False, WD_ALIGN_PARAGRAPH.LEFT, 2),
        ("Chu thich hinh", 13, True, WD_ALIGN_PARAGRAPH.CENTER, 6),
        ("Mo ta hinh", 13, False, WD_ALIGN_PARAGRAPH.LEFT, 0),
        ("Anh so do", 13, False, WD_ALIGN_PARAGRAPH.CENTER, 4),
        ("Vi du ky thuat", 12, False, WD_ALIGN_PARAGRAPH.LEFT, 6),
        ("Header", 13, False, WD_ALIGN_PARAGRAPH.CENTER, 0),
    ):
        style = doc.styles[name] if name in doc.styles else doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = normal
        font(style, size, bold)
        pf = style.paragraph_format
        pf.first_line_indent = Cm(0)
        pf.alignment = alignment
        pf.space_after = Pt(spacing)
        if name in {"Noi dung bang", "Anh so do"}:
            pf.line_spacing = 1.0
        if name in {"Anh so do", "Chu thich hinh", "Tieu de dau muc"}:
            pf.keep_with_next = True
        if name == "Mo ta hinh":
            pf.keep_together = True

    for name in ("TOC 1", "TOC 2", "TOC 3", "Table of Figures"):
        style = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH) if name not in doc.styles else doc.styles[name]
        style.base_style = normal
        font(style, 13)
        pf = style.paragraph_format
        pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf.first_line_indent = Cm(0)
        pf.left_indent = Cm({"TOC 2": 0.35, "TOC 3": 0.7}.get(name, 0))
        pf.space_after = Pt(2)
        pf.line_spacing = 1.0

    doc.sections[0].different_first_page_header_footer = True
    field(doc.sections[0].header.paragraphs[0], "PAGE")
    return doc


def field(paragraph, instruction, placeholder="1"):
    paragraph.add_run()._r.append(element("w:fldChar", fldCharType="begin", dirty="true"))
    instr = element("w:instrText")
    instr.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    instr.text = " " + instruction + " "
    paragraph.add_run()._r.append(instr)
    paragraph.add_run()._r.append(element("w:fldChar", fldCharType="separate"))
    paragraph.add_run(placeholder)
    paragraph.add_run()._r.append(element("w:fldChar", fldCharType="end"))


def front_heading(doc, title):
    p = doc.add_paragraph(title, "Tieu de dau muc")
    p.paragraph_format.page_break_before = True


def front_matter(doc, revision, fingerprint):
    p = doc.add_paragraph("NHÓM DỰ ÁN SC-04", "Bia")
    p.paragraph_format.space_after = Pt(104)
    doc.add_paragraph("TÀI LIỆU ĐẶC TẢ VÀ THIẾT KẾ HỆ THỐNG", "Bia")
    p = doc.add_paragraph(PROJECT.upper(), "Bia")
    p.paragraph_format.space_after = Pt(30)
    doc.add_paragraph("Phần I. Đặc tả yêu cầu phần mềm (SRS)", "Thong tin bia")
    doc.add_paragraph("Phần II. Thiết kế phần mềm (SDD)", "Thong tin bia")
    p = doc.add_paragraph(f"Phiên bản {VERSION}", "Thong tin bia")
    p.paragraph_format.space_before = Pt(104)
    doc.add_paragraph("Ngày 27 tháng 11 năm 2026", "Thong tin bia")

    front_heading(doc, "THÔNG TIN TÀI LIỆU")
    add_table(doc, [
        ["Thuộc tính", "Nội dung"],
        ["Mã dự án", "SC-04"],
        ["Tên hệ thống", PROJECT],
        ["Phiên bản / ngày cập nhật", f"{VERSION} / {DATE}"],
        ["Phạm vi", "Bản thử nghiệm lập, kiểm tra và quản lý lịch trực trên dữ liệu giả lập."],
        ["Căn cứ kỹ thuật", f"Mã nguồn SC-04 trên nền commit {revision}, gồm các thay đổi tại chỗ. Mã đối chiếu bản chụp {fingerprint[:12]}."],
        ["Nguồn biên soạn", "Hai tài liệu SRS, SDD và bộ sơ đồ PlantUML của SC-04. Bố cục tham chiếu bộ hồ sơ P120."],
    ])
    doc.add_heading("Lịch sử phiên bản", level=2)
    add_table(doc, [
        ["Phiên bản", "Ngày lập", "Nội dung"],
        ["1.0", DATE, "Lập đặc tả, thiết kế và sơ đồ theo mã nguồn SC-04 tại thời điểm đối chiếu."],
        [VERSION, DATE, "Cập nhật kiểm tra chức danh, ràng buộc cọc và cấu hình gốc của bộ quy tắc."],
    ])
    doc.add_paragraph(
        "Tài liệu mô tả các luồng hiện có, điều kiện sử dụng và các giới hạn quan sát được trong mã nguồn. "
        "Tiêu chí chấp nhận dùng làm căn cứ kiểm thử. Kết quả chạy kiểm tra được ghi trong hồ sơ rà soát."
    )
    front_heading(doc, "MỤC LỤC")
    field(doc.add_paragraph(), r'TOC \o "1-3" \h \z \u', "Cập nhật mục lục trong Word.")
    front_heading(doc, "DANH MỤC HÌNH")
    field(doc.add_paragraph(), r'TOC \h \z \c "Figure"', "Cập nhật danh mục hình trong Word.")


def clean_text(value):
    return value.replace("\u00a0", " ")


def inline(paragraph, token):
    bold = italic = False
    for child in token.children or []:
        kind = child.type
        if kind in {"strong_open", "strong_close"}:
            bold = kind.endswith("_open")
        elif kind in {"em_open", "em_close"}:
            italic = kind.endswith("_open")
        elif kind in {"softbreak", "hardbreak"}:
            if kind == "hardbreak":
                paragraph.add_run().add_break()
            else:
                paragraph.add_run(" ")
        elif kind in {"text", "code_inline", "image", "html_inline"}:
            value = child.content
            if value in {"<br>", "<br/>", "<br />"}:
                paragraph.add_run().add_break()
                continue
            run = paragraph.add_run(clean_text(value))
            if bold:
                run.bold = True
            if italic:
                run.italic = True


def add_table(doc, rows):
    table = doc.add_table(rows=len(rows), cols=len(rows[0]))
    table.autofit = False
    props = table._tbl.tblPr
    borders = element("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        borders.append(element("w:" + edge, val="single", sz=4, color="000000"))
    props.append(borders)
    margins = element("w:tblCellMar")
    for edge, value in (("top", 45), ("bottom", 45), ("left", 80), ("right", 80)):
        margins.append(element("w:" + edge, w=value, type="dxa"))
    props.append(margins)
    table.rows[0]._tr.get_or_add_trPr().append(element("w:tblHeader", val="true"))
    count = len(rows[0])
    def content(v):
        return v if isinstance(v, str) else v.content

    # Derive widths from the actual text so identifier columns stay compact.
    scores = []
    for col in range(count):
        sizes = sorted(min(120, len(content(row[col]))) for row in rows)
        score = max(len(content(rows[0][col])), sizes[math.ceil((len(sizes) - 1) * 0.7)])
        scores.append(max(3, score ** 0.63))
    widths = [min(2, 9 / count) + (16 - min(2, 9 / count) * count) * s / sum(scores) for s in scores]
    for col, width in zip(table.columns, widths):
        col.width = Cm(width)
    for row_index, values in enumerate(rows):
        row = table.rows[row_index]
        row._tr.get_or_add_trPr().append(element("w:cantSplit"))
        for idx, (cell, value) in enumerate(zip(row.cells, values)):
            cell.width = Cm(widths[idx])
            p = cell.paragraphs[0]
            p.style = "Noi dung bang"
            if isinstance(value, str):
                p.add_run(value)
            else:
                inline(p, value)
            if row_index == 0:
                p.paragraph_format.keep_with_next = True
                for run in p.runs:
                    run.bold = True
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = Pt(1)


def add_figure(doc, spec, number, manifest):
    folder = BASE / "plantuml"
    path = folder / spec["png"]
    svg = folder / spec["svg"]
    with Image.open(path) as img:
        px, py = img.size
    landscape = px / py > 1.42
    current_landscape = doc.sections[-1].orientation == WD_ORIENT.LANDSCAPE
    if landscape != current_landscape:
        page(doc.add_section(WD_SECTION_START.NEW_PAGE), landscape=landscape)
    width_limit, height_limit = (24.7, 13.6) if landscape else (16, 21.0)
    width = min(width_limit, height_limit * px / py)
    p = doc.add_paragraph(style="Anh so do")
    p.paragraph_format.page_break_before = landscape and current_landscape
    pic = p.add_run().add_picture(str(path), width=Cm(width))
    pic._inline.docPr.set("descr", spec["title"])
    embedded = svg.is_file()
    if embedded:
        part = Part(PackURI(f"/word/media/sc04-figure-{number:02}.svg"), "image/svg+xml",
                    svg.read_bytes(), doc.part.package)
        rid = doc.part.relate_to(part, RELATIONSHIP_TYPE.IMAGE)
        blip = pic._inline.xpath(".//a:blip")[0]
        blip.append(parse_xml(
            '<a:extLst xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            '<a:ext uri="{96DAC541-7B7A-43D3-8B79-37D633B846F1}">'
            '<asvg:svgBlip xmlns:asvg="http://schemas.microsoft.com/office/drawing/2016/SVG/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            f'r:embed="{rid}"/></a:ext></a:extLst>'
        ))
    p = doc.add_paragraph("Hình ", "Chu thich hinh")
    field(p, "SEQ Figure \\* ARABIC", str(number))
    p.add_run(". " + spec["title"])
    doc.add_paragraph(spec["description"], "Mo ta hinh")
    manifest.append({
        **spec, "number": number, "source": f"plantuml/{spec['source']}",
        "orientation": "landscape" if landscape else "portrait",
        "png_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "embedded_svg": embedded, "pixels": [px, py], "width_cm": round(width, 2),
    })


def convert(doc, source, figures, manifest):
    tokens = PARSER.parse(source)
    items = []
    start_new_page = False
    skip_bullets = []

    def flush_figures():
        nonlocal start_new_page, items
        for item in items:
            add_figure(doc, item, len(manifest) + 1, manifest)
            start_new_page = True
        items = []

    def paragraph(style=None):
        nonlocal start_new_page
        if doc.sections[-1].orientation == WD_ORIENT.LANDSCAPE:
            page(doc.add_section(WD_SECTION_START.NEW_PAGE))
            start_new_page = False
        p = doc.add_paragraph(style=style)
        if start_new_page:
            p.paragraph_format.page_break_before = True
            start_new_page = False
        return p

    i = 0
    while i < len(tokens):
        tk = tokens[i]
        if tk.type == "heading_open":
            level = int(tk.tag[1:])
            label = tokens[i + 1].content
            if level == 1:
                i += 3
                continue
            if level <= 3:
                flush_figures()
                match = re.match(r"(?:[IVX]+\.)?(\d+(?:\.\d+)*)", label)
                items = figures.get(match.group(1), []) if match else []
            inline(paragraph(f"Heading {min(level, 4)}"), tokens[i + 1])
            i += 3
            continue
        if tk.type == "table_open":
            rows = []
            while tokens[i].type != "table_close":
                if tokens[i].type == "tr_open":
                    rows.append([])
                elif tokens[i].type == "inline":
                    rows[-1].append(tokens[i])
                i += 1
            add_table(doc, rows)
        elif tk.type == "paragraph_open":
            p = paragraph()
            if skip_bullets:
                pf = p.paragraph_format
                pf.left_indent, pf.first_line_indent = Cm(0.65 * len(skip_bullets)), Cm(-0.5)
                p.add_run(skip_bullets[-1] or "– ")
                skip_bullets[-1] = "  "
            inline(p, tokens[i + 1])
            i += 2
        elif tk.type in {"ordered_list_open", "bullet_list_open"}:
            skip_bullets.append("1. " if tk.type == "ordered_list_open" else "")
        elif tk.type in {"ordered_list_close", "bullet_list_close"}:
            skip_bullets.pop()
        elif tk.type == "list_item_open" and skip_bullets:
            skip_bullets[-1] = (tk.info + ". ") if tk.info.isdigit() else ""
        elif tk.type in {"fence", "code_block"}:
            paragraph("Vi du ky thuat").add_run(tk.content.rstrip())
        i += 1
    flush_figures()


def main():
    REVIEW.mkdir(exist_ok=True)
    baseline = json.loads((REVIEW / "source-baseline.json").read_text(encoding="utf-8"))
    figures = json.loads((BASE / "plantuml" / "figure-manifest.json").read_text(encoding="utf-8"))
    doc = make_document()
    front_matter(doc, baseline["base_commit"], baseline["sha256"])
    manifest = []
    for part, (filename, title) in zip(("SRS", "SDD"), SOURCES):
        p = doc.add_heading(title, level=1)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.page_break_before = True
        # Keep the opening section heading with the part title.
        mapping = {}
        for figure in figures:
            if figure["part"] == part:
                anchor = re.match(r"\d+(?:\.\d+)*", figure["anchor"]).group()
                mapping.setdefault(anchor, []).append(figure)
        convert(doc, (BASE / filename).read_text(encoding="utf-8-sig"), mapping, manifest)
    if [item["png"] for item in manifest] != [item["png"] for item in figures]:
        raise ValueError("Some figures could not be located in the source section headings.")
    p = doc.add_heading("PHỤ LỤC. NGUỒN SƠ ĐỒ VÀ QUY ƯỚC ĐỐI CHIẾU", level=1)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.page_break_before = True
    doc.add_paragraph(
        "Các tệp PlantUML, PNG và SVG nằm cùng nhau trong thư mục plantuml. "
        "Tệp Sơ đồ kiến trúc SC-04.txt cung cấp thêm nguồn Mermaid cho hình tổng quan. "
        "Mã đối chiếu các tệp và thống kê phân trang nằm trong thư mục word-review."
    )
    add_table(doc, [["Hình", "Nội dung", "Tệp nguồn PlantUML"]] + [
        [str(item["number"]), item["title"], Path(item["source"]).name] for item in manifest
    ])
    doc.save(REVIEW / "SC-04-draft.docx")
    (REVIEW / "figure-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
