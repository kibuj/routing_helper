import json
from docx import Document

doc=Document(r"C:\Users\sofia\Downloads\РГР_маршрутизація_Інтернет_довіри.docx")
out={"paragraphs":{i:doc.paragraphs[i].text for i in list(range(0,10))+list(range(56,84)) if i<len(doc.paragraphs)},"table4":[[c.text for c in row.cells] for row in doc.tables[4].rows]}
json.dump(out,open("tmp_rgr_context.json","w",encoding="utf8"),ensure_ascii=False,indent=2)
