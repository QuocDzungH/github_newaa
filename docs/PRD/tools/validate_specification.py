"""Check the exported pages and OOXML before copying the reviewed file to its final name."""

import argparse
import hashlib
import json
import re
import shutil
import zipfile
from pathlib import Path

import pymupdf as fitz
from docx import Document
from PIL import Image, ImageDraw

BASE = Path(__file__).resolve().parents[1]
REVIEW = BASE / "word-review"
DRAFT = REVIEW / "SC-04-draft.docx"
FINAL = BASE / "Tài liệu đặc tả và thiết kế SC-04.docx"


def ids_in(text):
    return set(re.findall(r"\b(?:FR|NFR|UC|AC)-\d{2}\b", text))


def render_previews(pdf, figures, folder):
    folder.mkdir(parents=True, exist_ok=True)
    figure_pages = {item["picture_page"] for item in figures}
    for p in (1, 2, 3, *sorted(figure_pages)):
        page = pdf[p - 1]
        page.get_pixmap(matrix=fitz.Matrix(1.08, 1.08), alpha=False).save(folder / f"page-{p:03}.png")
    for start in range(0, len(pdf), 24):
        contact = Image.new("RGB", (192 * 6, 208 * 4), "#dedede")
        labels = ImageDraw.Draw(contact)
        for j in range(start, min(start + 24, len(pdf))):
            page = pdf[j]
            scale = min(172 / page.rect.width, 182 / page.rect.height)
            img = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
            offset = j - start
            x, y = offset % 6 * 192, offset // 6 * 208
            cell = Image.frombytes("RGB", (img.width, img.height), img.samples)
            contact.paste(cell, (x + (192 - img.width) // 2, y + 3))
            labels.text((x + 12, y + 186), f"{j + 1:02}", fill="black")
        contact.save(folder / f"contact-{start // 24 + 1:02}.png")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--previews", type=Path)
    ap.add_argument("--release", action="store_true")
    args = ap.parse_args()
    layout = json.loads((REVIEW / "word-layout.json").read_text(encoding="utf-8"))
    manifest = json.loads((REVIEW / "figure-manifest.json").read_text(encoding="utf-8"))
    doc = Document(DRAFT)
    full_text = "\n".join(p.text for p in doc.paragraphs)
    full_text += "\n" + "\n".join(c.text for t in doc.tables for r in t.rows for c in r.cells)
    expected_ids = set()
    for f in BASE.glob("0[12]-*.md"):
        expected_ids |= ids_in(f.read_text(encoding="utf-8-sig"))
    missing_ids = sorted(expected_ids - ids_in(full_text))
    source_hashes = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in BASE.glob("0[12]-*.md")}
    with zipfile.ZipFile(DRAFT) as package:
        embedded_svg_hashes = [hashlib.sha256(package.read(name)).hexdigest()
                               for name in package.namelist() if name.endswith(".svg")]
        active_crops = len(re.findall(rb'<a:srcRect\b[^>]*\b[ltrb]="-?[1-9]', package.read("word/document.xml")))
    svg_count = len(embedded_svg_hashes)
    assert sorted(embedded_svg_hashes) == sorted(item["svg_sha256"] for item in manifest)
    a4_sections = 0
    for section in doc.sections:
        size = sorted(round(value.cm, 1) for value in (section.page_width, section.page_height))
        margins = tuple(round(value.cm, 1) for value in
                        (section.left_margin, section.right_margin, section.top_margin, section.bottom_margin))
        if size == [21, 29.7] and margins == (3, 2, 2, 2):
            a4_sections += 1
    figure_issues = []
    blank = []
    field_errors = []
    off_page = []
    font_issues = []
    with fitz.open(REVIEW / "SC-04-review.pdf") as pdf:
        assert len(pdf) == layout["pages"], (len(pdf), layout["pages"])
        figure_pages = {item["picture_page"] for item in layout["figures"]}
        for i, page in enumerate(pdf, 1):
            content = page.get_text()
            meaningful = re.sub(r"^\s*\d+\s*$", "", content, flags=re.M).strip()
            if not meaningful:
                blank.append(i)
            if re.search(r"Error!|Lỗi! Không tìm thấy|Bookmark not defined|No table of .* entries found", content, re.I):
                field_errors.append(i)
            for block in page.get_text("blocks"):
                x0, y0, x1, y1 = block[:4]
                if x0 < -0.5 or y0 < -0.5 or x1 > page.rect.width + 0.5 or y1 > page.rect.height + 0.5:
                    off_page.append(i)
                    break
            if i not in figure_pages:
                fonts = {span["font"] for block in page.get_text("dict")["blocks"] if block["type"] == 0
                         for line in block["lines"] for span in line["spans"] if span["text"].strip()}
                unexpected = sorted(name for name in fonts if not name.startswith("TimesNewRoman"))
                if unexpected:
                    font_issues.append({"page": i, "fonts": unexpected})
        for m, f in zip(manifest, layout["figures"]):
            number = m["number"]
            same_page = f["picture_page"] == f["caption_page"] == f["description_page"]
            caption = f"Hình {number}. {m['title']}"
            pdf_text = pdf[f["picture_page"] - 1].get_text()
            if not same_page or f["caption"] != caption or caption not in " ".join(pdf_text.split()):
                figure_issues.append(number)
        if args.previews:
            render_previews(pdf, layout["figures"], args.previews)
    summary = {
        "pages": layout["pages"],
        "a4_sections_with_expected_margins": a4_sections,
        "tables": layout["tables"],
        "figures": len(manifest),
        "embedded_svg_originals": svg_count,
        "active_image_crops": active_crops,
        "blank_pages": blank,
        "field_errors": field_errors,
        "text_outside_page": off_page,
        "unexpected_text_fonts": font_issues,
        "figure_pagination_issues": figure_issues,
        "missing_requirement_or_acceptance_ids": missing_ids,
        "source_sha256": source_hashes,
        "docx_sha256": hashlib.sha256(DRAFT.read_bytes()).hexdigest(),
    }
    (REVIEW / "final-validation.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=True, indent=2))
    assert layout["contents"] == layout["figure_lists"] == 1
    assert a4_sections == layout["sections"]
    assert len(manifest) == len(layout["figures"]) == svg_count
    assert not any((blank, field_errors, off_page, font_issues, figure_issues, missing_ids, active_crops))
    if args.release:
        shutil.copy2(DRAFT, FINAL)


if __name__ == "__main__":
    main()
