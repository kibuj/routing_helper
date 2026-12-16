from docx import Document
from docx.enum.text import WD_COLOR_INDEX

doc = Document("output/РГР_маршрутизація_заповнена.docx")
yellow = []
for p in doc.paragraphs:
    yellow += [r.text for r in p.runs if r.font.highlight_color == WD_COLOR_INDEX.YELLOW]
for t in doc.tables:
    for row in t.rows:
        for cell in row.cells:
            for p in cell.paragraphs:
                yellow += [r.text for r in p.runs if r.font.highlight_color == WD_COLOR_INDEX.YELLOW]
print("tables", len(doc.tables), "images", len(doc.inline_shapes), "yellow", len(yellow))
print("remaining", yellow)
print([[c.text for c in row.cells] for row in doc.tables[4].rows])
