from __future__ import annotations

import json
from docx import Document
from docx.enum.text import WD_COLOR_INDEX

SRC = r"C:\Users\sofia\Downloads\РГР_маршрутизація_Інтернет_довіри.docx"
doc = Document(SRC)
found = []
for pi, paragraph in enumerate(doc.paragraphs):
    for ri, run in enumerate(paragraph.runs):
        if run.font.highlight_color in (WD_COLOR_INDEX.YELLOW, WD_COLOR_INDEX.BRIGHT_GREEN):
            found.append({"kind":"run","paragraph":pi,"run":ri,"text":run.text,"highlight":str(run.font.highlight_color),"paragraph_text":paragraph.text})
for ti, table in enumerate(doc.tables):
    for ri, row in enumerate(table.rows):
        for ci, cell in enumerate(row.cells):
            for pi, paragraph in enumerate(cell.paragraphs):
                for runi, run in enumerate(paragraph.runs):
                    if run.font.highlight_color in (WD_COLOR_INDEX.YELLOW, WD_COLOR_INDEX.BRIGHT_GREEN):
                        found.append({"kind":"table_run","table":ti,"row":ri,"cell":ci,"paragraph":pi,"run":runi,"text":run.text,"highlight":str(run.font.highlight_color),"cell_text":cell.text})
            shd = cell._tc.tcPr.find("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}shd") if cell._tc.tcPr is not None else None
            if shd is not None and shd.get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}fill") in ("FFFF00", "FFF2CC", "FFFF99"):
                found.append({"kind":"cell_shading","table":ti,"row":ri,"cell":ci,"text":cell.text,"fill":shd.get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}fill")})
with open("tmp_rgr_yellow.json","w",encoding="utf-8") as f: json.dump(found,f,ensure_ascii=False,indent=2)
print(json.dumps({"paragraphs":len(doc.paragraphs),"tables":len(doc.tables),"yellow":len(found)},ensure_ascii=False))
