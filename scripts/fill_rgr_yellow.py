from __future__ import annotations

import shutil
from pathlib import Path

from docx import Document
from docx.enum.text import WD_COLOR_INDEX, WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(r"C:\Users\sofia\Downloads\РГР_маршрутизація_Інтернет_довіри.docx")
OUT_DIR = ROOT / "output"; OUT_DIR.mkdir(exist_ok=True)
OUT = OUT_DIR / "РГР_маршрутизація_заповнена.docx"
FIG = ROOT / "output" / "course_assets" / "figure_3_6.png"

INTRO = (
    "У серії з 20% випадково недовірених вузлів за λ = 0,3 метод M8 зменшив "
    "UTN з 0,492 для M1 до 0,014 (на 97,1%), але stretch зріс до 1,17. "
    "За λ = 0,7 метод M5 зменшив MLU з 0,70 для M1 до 0,48 (на 31,8%), "
    "зберігши повну досяжність."
)
VERIFY = (
    "Додаткові великі топології зі статті в межах цієї РГР не відтворювалися. "
    "Натомість проведено перевірки властивостей реалізації: M7 при P = 0 повністю "
    "збігається з M1, а M7 при P = 100 збігається з M8 за UTN, довжиною шляху "
    "та MLU. M6 за випадкових 20% недовірених вузлів забезпечив UTN = 0, "
    "але досяжність знизилася до 88%. На мережі-ланцюжку M4 збігся з M1, "
    "що підтвердило коректність ECMP за відсутності альтернативних рівноцінних шляхів."
)
RESULTS = (
    "На основному сценарії зональної недовіри (радіус 2), hotspot-трафіку та λ = 0,9 "
    "M8 зменшив UTN з 0,820 для M1 до 0,330, тобто на 59,8%, а частку трафіку через "
    "недовірені вузли UTS — з 46,6% до 26,7%. Ціна такого захисту — зростання stretch "
    "з 1,00 до 1,13 і MLU з 0,90 до 1,18. M6 усунув недовірений транзит повністю, "
    "але досяжність становила лише 73,6%. M7 з P = 10 у цьому сценарії дав ті самі "
    "UTN, UTS і MLU, що й M8. Отже, гіпотези щодо переваги M5 за MLU і компромісу "
    "довіра ↔ навантаження підтвердилися; жорстке виключення M6 має ціну у втраті досяжності."
)
CONCLUSION = (
    "Кількісні експерименти підтвердили компроміс між довірою та завантаженням. "
    "За 20% випадково недовірених вузлів M8 зменшив UTN з 0,492 до 0,014, але "
    "подовжив маршрути: stretch дорівнював 1,17. У сценарії зональної недовіри та hotspot-трафіку "
    "M8 зменшив UTN на 59,8% відносно M1, але MLU зріс з 0,90 до 1,18. M6 гарантував "
    "UTN = 0, проте досяжність у цьому сценарії становила 73,6%. Для зниження навантаження "
    "найкращим був M5: за λ = 0,7 він зменшив MLU з 0,70 до 0,48."
)

TABLE = [
    ["M1", "0,820", "46,9%", "100,0%", "1,00", "0,90", "46,6%"],
    ["M4", "0,815", "46,6%", "100,0%", "1,00", "0,85", "46,3%"],
    ["M5", "0,803", "45,7%", "100,0%", "1,03", "0,56", "45,4%"],
    ["M6", "0,000", "0,0%", "73,6%", "1,07", "0,93", "0,0%"],
    ["M7 (P = 10)", "0,330", "26,4%", "100,0%", "1,13", "1,18", "26,7%"],
    ["M8", "0,330", "26,4%", "100,0%", "1,13", "1,18", "26,7%"],
]

def set_run(run, text):
    run.text = text
    run.font.highlight_color = None
    run.font.name = "Times New Roman"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(12)

def replace_yellow(doc, needle, text):
    for p in doc.paragraphs:
        if needle in p.text:
            for run in p.runs:
                if "[ВСТАВИТИ:" in run.text:
                    set_run(run, text)
                    return p
    raise ValueError(needle)

def insert_after(paragraph, image_path):
    p = paragraph.insert_paragraph_before()
    paragraph._p.addnext(p._p)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(image_path), width=Inches(5.9))
    cap = paragraph.insert_paragraph_before()
    p._p.addnext(cap._p)
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = cap.add_run("Рисунок 3 — Компроміс між UTS та MLU: Zone r=2, hotspot, λ = 0,9")
    r.italic = True; r.font.name = "Times New Roman"; r._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman"); r.font.size = Pt(11)

def main():
    if not FIG.exists():
        raise FileNotFoundError(f"Missing chart: {FIG}")
    shutil.copy2(SRC, OUT)
    doc = Document(OUT)
    replace_yellow(doc, "ключовими кількісними", INTRO)
    replace_yellow(doc, "результати відтворення", VERIFY)
    results_p = replace_yellow(doc, "рисунок «UTS проти MLU»", RESULTS)
    insert_after(results_p, FIG)
    replace_yellow(doc, "кількісні результати експериментів", CONCLUSION)
    table = doc.tables[4]
    for row, values in zip(table.rows[1:], TABLE):
        for cell, value in zip(row.cells, values):
            for run in cell.paragraphs[0].runs:
                run.text = ""
            run = cell.paragraphs[0].add_run(value)
            set_run(run, value)
            cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    # Safety: clear any remaining yellow placeholders, retaining unrelated formatting.
    for p in doc.paragraphs:
        for run in p.runs:
            if run.font.highlight_color == WD_COLOR_INDEX.YELLOW:
                run.font.highlight_color = None
    for tbl in doc.tables:
        for row in tbl.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    for run in p.runs:
                        if run.font.highlight_color == WD_COLOR_INDEX.YELLOW:
                            run.font.highlight_color = None
    doc.save(OUT)
    print(OUT)

if __name__ == "__main__":
    main()
