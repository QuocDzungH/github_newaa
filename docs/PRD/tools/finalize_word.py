"""Update native Word fields, check figure pagination and export a review PDF."""

import json
import os
import sys
import tempfile
from pathlib import Path

DEPS = Path(tempfile.gettempdir()) / "sc04-word-deps"
if DEPS.is_dir():
    sys.path[:0] = [str(DEPS), str(DEPS / "win32"), str(DEPS / "win32" / "lib")]
    dlls = os.add_dll_directory(str(DEPS / "pywin32_system32"))

from win32com.client import DispatchEx

REVIEW = Path(__file__).resolve().parents[1] / "word-review"
DRAFT = REVIEW / "SC-04-draft.docx"
PDF = REVIEW / "SC-04-review.pdf"


def update():
    word = DispatchEx("Word.Application")
    doc = None
    try:
        word.Visible = False
        word.DisplayAlerts = 0
        word.ScreenUpdating = False
        word.AutomationSecurity = 3
        doc = word.Documents.Open(str(DRAFT), False, False, False)
        for item in doc.Fields:
            if item.Code.Text.strip().startswith("SEQ "):
                item.Update()
        for item in doc.TablesOfContents:
            item.Update()
        for item in doc.TablesOfFigures:
            item.Update()
        doc.Repaginate()
        for item in doc.TablesOfContents:
            item.UpdatePageNumbers()
        for item in doc.TablesOfFigures:
            item.UpdatePageNumbers()
        for section in doc.Sections:
            section.Headers(1).Range.Fields.Update()
        doc.Repaginate()
        figures = []
        for shape in doc.InlineShapes:
            picture = shape.Range.Paragraphs(1)
            caption = picture.Next()
            notes = caption.Next()
            figures.append({
                "caption": caption.Range.Text.strip(),
                "picture_page": shape.Range.Information(3),
                "caption_page": caption.Range.Information(3),
                "description_page": notes.Range.Information(3),
                "width_pt": round(shape.Width, 2),
                "height_pt": round(shape.Height, 2),
            })
        layout = {
            "pages": doc.ComputeStatistics(2),
            "sections": doc.Sections.Count,
            "tables": doc.Tables.Count,
            "contents": doc.TablesOfContents.Count,
            "figure_lists": doc.TablesOfFigures.Count,
            "figures": figures,
        }
        doc.Save()
        if PDF.exists():
            PDF.unlink()
        doc.ExportAsFixedFormat(str(PDF), 17, False, 0, 0, 1, 1, 0, True, False, 1, True, False, False)
        (REVIEW / "word-layout.json").write_text(
            json.dumps(layout, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"Word: {layout['pages']} pages, {layout['tables']} tables, {len(figures)} figures.")
    finally:
        if doc is not None:
            doc.Close(0)
        word.Quit(0)


if __name__ == "__main__":
    update()
