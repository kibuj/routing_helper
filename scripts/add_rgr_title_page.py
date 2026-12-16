from __future__ import annotations

import shutil
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt


SOURCE = Path(sys.argv[1])
DESTINATION = Path(sys.argv[2])


def add_title_paragraph(doc: Document, created: list, text: str = "", *, align=None,
                        bold: bool = False, left=None, after=None, before=None,
                        size: float = 14, line_spacing: float | None = 1.5):
    p = doc.add_paragraph()
    created.append(p._p)
    if align is not None:
        p.alignment = align
    if left is not None:
        p.paragraph_format.left_indent = Inches(left)
    if after is not None:
        p.paragraph_format.space_after = Inches(after)
    if before is not None:
        p.paragraph_format.space_before = Inches(before)
    if line_spacing is not None:
        p.paragraph_format.line_spacing = line_spacing
    run = p.add_run(text)
    run.bold = bold
    run.font.name = "Times New Roman"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(size)
    return p


def main() -> None:
    DESTINATION.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SOURCE, DESTINATION)
    doc = Document(DESTINATION)

    # Preserve the existing RGR as page 2 onward; insert only a reference-matched cover.
    created = []
    centered = WD_ALIGN_PARAGRAPH.CENTER

    add_title_paragraph(doc, created, "Міністерство освіти і науки України", align=centered)
    add_title_paragraph(doc, created, "Національний університет «Львівська політехніка»", align=centered)
    add_title_paragraph(doc, created, "Кафедра автоматизованих систем управління", align=centered, after=1.25)

    add_title_paragraph(doc, created, "РОЗРАХУНКОВО-ГРАФІЧНА РОБОТА", align=centered, bold=True, size=16, after=0.0833)
    add_title_paragraph(doc, created, "з дисципліни «Передові інформаційні технології»", align=centered, after=0.25)
    add_title_paragraph(doc, created, "на тему:", align=centered)
    add_title_paragraph(
        doc,
        created,
        "«Порівняльний аналіз методів маршрутизації для «Інтернету довіри» в мережах з недовіреними вузлами та нерівномірним навантаженням»",
        align=centered,
        bold=True,
        after=0.903,
    )

    block_left = 3.89
    add_title_paragraph(doc, created, "Виконав:", left=block_left)
    add_title_paragraph(doc, created, "студент групи КНУС-11", left=block_left)
    add_title_paragraph(doc, created, "Креховецький Богдан Юрійович", left=block_left)
    add_title_paragraph(doc, created, "", left=block_left)
    add_title_paragraph(doc, created, "Перевірив:", left=block_left)
    add_title_paragraph(doc, created, "_______________________", left=block_left)
    add_title_paragraph(doc, created, "(прізвище та ініціали)", left=block_left)
    add_title_paragraph(doc, created, "", left=block_left)
    add_title_paragraph(doc, created, "Оцінка: ____________", left=block_left)
    add_title_paragraph(doc, created, "Підпис: ____________", left=block_left)
    add_title_paragraph(doc, created, "Львів – 2026", align=centered, before=0.833, line_spacing=None)

    page_break = doc.add_page_break()
    created.append(page_break._p)

    body = doc._body._element
    for position, element in enumerate(created):
        body.remove(element)
        body.insert(position, element)

    doc.save(DESTINATION)


if __name__ == "__main__":
    main()
