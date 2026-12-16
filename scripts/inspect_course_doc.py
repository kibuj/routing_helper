from __future__ import annotations

import glob
import json
import os
from docx import Document

p = max(glob.glob(r"C:\Users\sofia\Downloads\*.docx"), key=os.path.getmtime)
d = Document(p)
need = ("3.7.", "3.8.", "Розділ 4", "Висновки", "Додатки", "Примітка до чернетки", "⟦")
rows = [{"index": i, "text": q.text} for i, q in enumerate(d.paragraphs) if any(s in q.text for s in need)]
tables = []
for i, table in enumerate(d.tables):
    tables.append({"index": i, "rows": [[cell.text for cell in row.cells] for row in table.rows]})
with open("tmp_course_doc_inspect.json", "w", encoding="utf-8") as f:
    json.dump({"source": p, "paragraphs": rows, "tables": tables}, f, ensure_ascii=False, indent=2)
