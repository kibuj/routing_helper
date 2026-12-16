"""Fill the supplied course-work DOCX from the verified experiment artefacts."""
from __future__ import annotations

import csv
import shutil
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.shared import Cm, Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(r"C:\Users\sofia\Downloads\Курсова робота маршрутизація для Інтернету довіри (1).docx")
OUT_DIR = ROOT / "output"
OUT_DIR.mkdir(exist_ok=True)
OUT = OUT_DIR / "Курсова_маршрутизація_з_результатами.docx"
ASSETS = OUT_DIR / "course_assets"
ASSETS.mkdir(exist_ok=True)
HANDOFF = ROOT / "agent_handoff"

ROWS = list(csv.DictReader((HANDOFF / "results.csv").open(encoding="utf-8-sig")))
FONT = r"C:\Windows\Fonts\times.ttf"
FONT_BOLD = r"C:\Windows\Fonts\timesbd.ttf"


def num(value, places=2):
    return f"{float(value):.{places}f}".replace(".", ",")


def by(exp, match=()):
    return [r for r in ROWS if r["experiment"] == exp and all(x in r["scenario"] for x in match)]


def one(exp, scenario, method):
    return next(r for r in ROWS if r["experiment"] == exp and r["scenario"] == scenario and r["method"] == method)


def mk_pair(name, left, right, labels=("M1", "M8")):
    im1, im2 = Image.open(left).convert("RGB"), Image.open(right).convert("RGB")
    maxw, h = 1200, 760
    def fit(im):
        scale = min(maxw / im.width, h / im.height)
        return im.resize((int(im.width * scale), int(im.height * scale)), Image.Resampling.LANCZOS)
    im1, im2 = fit(im1), fit(im2)
    canvas = Image.new("RGB", (maxw * 2 + 60, h + 80), "white")
    for x, im in ((20, im1), (maxw + 40, im2)):
        canvas.paste(im, (x + (maxw - im.width) // 2, 50 + (h - im.height) // 2))
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.truetype(FONT_BOLD, 26)
    draw.text((30, 12), labels[0], fill="#111827", font=font)
    draw.text((maxw + 50, 12), labels[1], fill="#111827", font=font)
    dest = ASSETS / name
    canvas.save(dest, quality=94)
    return dest


def mk_grid(name, items):
    cell_w, cell_h, gap = 1100, 650, 30
    canvas = Image.new("RGB", (cell_w * 2 + gap * 3, cell_h * 2 + gap * 3 + 50), "white")
    draw = ImageDraw.Draw(canvas); font = ImageFont.truetype(FONT_BOLD, 24)
    for i, (label, path) in enumerate(items):
        image = Image.open(path).convert("RGB")
        scale = min(cell_w / image.width, cell_h / image.height)
        image = image.resize((int(image.width * scale), int(image.height * scale)), Image.Resampling.LANCZOS)
        col, row = i % 2, i // 2
        x = gap + col * (cell_w + gap) + (cell_w - image.width) // 2
        y = 50 + gap + row * (cell_h + gap) + (cell_h - image.height) // 2
        canvas.paste(image, (x, y)); draw.text((gap + col * (cell_w + gap), 12 + row * (cell_h + gap)), label, fill="#111827", font=font)
    dest = ASSETS / name; canvas.save(dest, quality=94); return dest


def chart(path, title, xlabel, ylabel, series, scatter=False):
    W, H, L, T, R, B = 1500, 900, 150, 90, 70, 140
    img = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(img)
    title_f = ImageFont.truetype(FONT_BOLD, 34); label_f = ImageFont.truetype(FONT, 24); small_f = ImageFont.truetype(FONT, 20)
    xs = [x for values in series.values() for x, _ in values]; ys = [y for values in series.values() for _, y in values]
    xmin, xmax = min(xs), max(xs); ymin, ymax = min(0, min(ys)), max(ys)
    if xmax == xmin: xmax += 1
    if ymax == ymin: ymax += 1
    ymax *= 1.12
    def X(x): return L + (W-L-R)*(x-xmin)/(xmax-xmin)
    def Y(y): return H-B - (H-T-B)*(y-ymin)/(ymax-ymin)
    d.text((W//2, 20), title, font=title_f, fill="#111827", anchor="ma")
    d.line((L,T,L,H-B), fill="#374151", width=3); d.line((L,H-B,W-R,H-B), fill="#374151", width=3)
    for i in range(6):
        y = ymin + (ymax-ymin)*i/5; yy=Y(y)
        d.line((L,yy,W-R,yy), fill="#e5e7eb", width=2)
        d.text((L-15,yy), num(y,2),font=small_f,fill="#374151",anchor="rm")
    xvals=sorted(set(xs))
    for x in xvals:
        d.text((X(x),H-B+18),num(x,1),font=small_f,fill="#374151",anchor="ma")
    d.text((W//2,H-45),xlabel,font=label_f,fill="#111827",anchor="ma")
    d.text((35,(H-T-B)//2+T),ylabel,font=label_f,fill="#111827",anchor="mm")
    colors=["#2563eb","#dc2626","#16a34a","#9333ea","#ea580c","#0891b2","#be123c","#64748b"]
    for idx,(name,values) in enumerate(series.items()):
        color=colors[idx%len(colors)]; pts=[(X(x),Y(y)) for x,y in values]
        if not scatter and len(pts)>1: d.line(pts,fill=color,width=4)
        for px,py in pts: d.ellipse((px-7,py-7,px+7,py+7),fill=color,outline="white",width=2)
        lx=170+(idx%4)*300; ly=H-90+(idx//4)*32
        d.rectangle((lx,ly,lx+20,ly+20),fill=color); d.text((lx+28,ly+10),name,font=small_f,fill="#111827",anchor="lm")
    img.save(path)


def create_assets():
    s = HANDOFF / "screens"
    mk_grid("figure_3_1_ui.png", [("Мережа", s / "UI_1_network.png"), ("Довіра і трафік", s / "UI_2_trust_traffic.png"), ("Методи і пріоритети", s / "UI_3_methods_priorities.png"), ("Результати", s / "UI_4_results.png")])
    mk_pair("figure_3_2_a.png", s / "E2_A_M1_routes.png", s / "E2_A_M8_routes.png", ("M1", "M8"))
    mk_pair("figure_3_3_b.png", s / "E2_B_M8_routes.png", s / "E2_B_M6_unreachable.png", ("M8", "M6"))
    e1 = defaultdict(list)
    for r in sorted(by("E1"), key=lambda x:(float(x["lambda"]), x["method"])):
        e1[r["method"]].append((float(r["lambda"]), float(r["MLU"])))
    chart(ASSETS / "figure_3_4.png", "Залежність MLU від λ", "Рівень навантаження λ", "MLU", e1)
    e3 = defaultdict(list)
    for p in (10,20,30):
        for r in [r for r in ROWS if r["experiment"] == "E3" and r["scenario"] in (f"E3_random{p}_base", f"E3_random{p}_M7_P10")]:
            if r["method"] in ("M1","M6","M7","M8"):
                label = "M7, P=10" if r["method"] == "M7" else r["method"]
                e3[label].append((p,float(r["UTN"])))
    chart(ASSETS / "figure_3_5.png", "UTN залежно від частки недовірених вузлів", "Недовірені вузли, %", "UTN", e3)
    e5 = {}
    for r in by("E5", ("random20_hotspot_lam0.9",)):
        e5[r["method"]] = [(float(r["MLU"]),float(r["UTS"])*100)]
    chart(ASSETS / "figure_3_6.png", "Компроміс UTS та MLU", "MLU", "UTS, %", e5, scatter=True)
    e6 = defaultdict(list)
    for r in by("E6"):
        if r["method"] in ("M1","M5","M6","M8"):
            e6[r["method"]].append((float(r["nodes"]),float(r["runtime"])))
    for vals in e6.values(): vals.sort()
    chart(ASSETS / "figure_3_7.png", "Час розрахунку залежно від розміру мережі", "Кількість вузлів", "Час, мс", e6)


def set_cell(cell, text, bold=False):
    cell.text = ""
    p=cell.paragraphs[0]; p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    run=p.add_run(str(text)); run.bold=bold; run.font.name="Times New Roman"; run._element.rPr.rFonts.set(qn("w:eastAsia"),"Times New Roman"); run.font.size=Pt(8)
    cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER


def shade(cell, color="D9EAF7"):
    tcPr=cell._tc.get_or_add_tcPr(); shd=OxmlElement("w:shd"); shd.set(qn("w:fill"),color); tcPr.append(shd)


def add_table_after(doc, anchor, headers, data):
    table=doc.add_table(rows=1, cols=len(headers)); table.style="Table Grid"; table.autofit=True
    for cell, text in zip(table.rows[0].cells,headers): set_cell(cell,text,True); shade(cell,"B4C7E7")
    for row in data:
        cells=table.add_row().cells
        for cell,text in zip(cells,row): set_cell(cell,text)
    anchor.addnext(table._tbl)
    return table._tbl


def paragraph_after(doc, anchor, text="", bold=False, center=False):
    p=doc.add_paragraph(); p.style="Normal"; p.paragraph_format.first_line_indent=Cm(1.25); p.paragraph_format.line_spacing=1.5
    p.alignment=WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.JUSTIFY
    r=p.add_run(text); r.bold=bold; r.font.name="Times New Roman"; r._element.rPr.rFonts.set(qn("w:eastAsia"),"Times New Roman"); r.font.size=Pt(14)
    anchor.addnext(p._p); return p._p


def figure_after(doc, anchor, image, caption):
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.add_run().add_picture(str(image),width=Inches(6.25)); anchor.addnext(p._p)
    cap=doc.add_paragraph(); cap.alignment=WD_ALIGN_PARAGRAPH.CENTER; cap.paragraph_format.line_spacing=1.0
    r=cap.add_run(caption); r.italic=True; r.font.name="Times New Roman"; r.font.size=Pt(12); cap._p.get_or_add_pPr(); p._p.addnext(cap._p)
    return cap._p


def replace_start(doc, start, replacement):
    p=next(p for p in doc.paragraphs if p.text.startswith(start))
    p.text=replacement
    for r in p.runs:
        r.font.name="Times New Roman"; r._element.rPr.rFonts.set(qn("w:eastAsia"),"Times New Roman"); r.font.size=Pt(14)
    p.paragraph_format.first_line_indent=Cm(1.25); p.paragraph_format.line_spacing=1.5; p.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
    return p


def remove_start(doc, start):
    p=next((p for p in doc.paragraphs if p.text.startswith(start)),None)
    if p is not None: p._element.getparent().remove(p._element)


def fill():
    create_assets(); shutil.copy2(SRC,OUT); doc=Document(OUT)
    # Clear all drafting markers, then refine factual setup paragraphs.
    remove_start(doc,"Примітка до чернетки")
    replace_start(doc,"Модулі:","Модулі програмного засобу: core.graph і core.routing (граф та алгоритми M1–M8), core.trust і core.traffic (моделі довіри й потоки), analysis (повтори, статистики та довірчі інтервали), sweep (дослідження залежності показників), routes_view і whatif (дерева маршрутів та аналіз зміни довіри), importers (CSV, GraphML і JSON), history (збереження запусків), а також модулі веб-інтерфейсу FastAPI. Усі випадкові величини керуються явним seed, тому сценарії відтворювані.")
    p=replace_start(doc,"Дашборд.","Дашборд підтримує генерацію та імпорт мереж, ручне й автоматичне позначення недовірених вузлів, рівномірний і hotspot-трафік, одночасне порівняння M1–M8, дерева маршрутів від заданого кореня, експорт CSV/JSON і графіки залежності показників від параметрів. На рисунку 3.1 показано кроки формування мережі та моделі довіри.")
    anchor=p._p; anchor=figure_after(doc,anchor,ASSETS/"figure_3_1_ui.png","Рисунок 3.1 — Основні кроки інтерфейсу дашборду")
    p=replace_start(doc,"⟦Додати результати відтворення", "Додаткові перевірки властивостей пройдено на географічній мережі з 30 вузлів (seed = 1). За відсутності недовірених вузлів M7 при P = 0 повністю збігся з M1, а M7 при P = 100 збігся з M8 за UTN, довжиною шляху й MLU. M6 за випадкових 20% недовірених вузлів не використовував їх як транзитні (UTN = 0), але досяжність знизилася до 88%. На мережі-ланцюжку M4 збігся з M1, що підтвердило коректність ECMP за відсутності альтернативних рівноцінних шляхів.")
    anchor=p._p; anchor=figure_after(doc,anchor,ASSETS/"figure_3_2_a.png","Рисунок 3.2 — Маршрути від A в сценарії A: M1 (ліворуч) і M8 (праворуч)")
    anchor=figure_after(doc,anchor,ASSETS/"figure_3_3_b.png","Рисунок 3.3 — Сценарій B: M8 (ліворуч) та недосяжні вузли для M6 (праворуч)")
    remove_start(doc,"⟦2–3 реальні топології")
    replace_start(doc,"Затримки каналів", "У проведених серіях використано випадкові географічні мережі розміром 20, 50, 100 і 200 вузлів. Затримки ребер генерувалися разом із топологією; ємності каналів мали значення з доступних класів 1, 2 і 4 умовні одиниці. Основні порівняння виконано на мережі з 50 вузлів і seed = 1; випадкові моделі довіри повторювалися 30 разів, масштабування — 10 разів.")

    # Section 3.7.
    e1=sorted(by("E1",("lam0.7",)),key=lambda r:r["method"])
    p=replace_start(doc,"⟦E1.","E1 — класичні методи без недовірених вузлів. За λ = 0,7 метод M5 зменшив MLU до 0,48, тоді як для M1 він дорівнював 0,70. Тобто зниження становило 31,8% за практично незмінної середньої довжини шляху. M4 також зменшив MLU до 0,64, але поступився M5. Для E1, E4 та E7 без випадкової довіри застосунок виконав один детермінований прогін; тому довірчі інтервали для цих рядків не заявляються.")
    anchor=p._p
    anchor=add_table_after(doc,anchor,["Метод","MLU","p95","Сер. хопів"],[[r["method"],num(r["MLU"]),num(r["util_p95"]),num(r["hops"])] for r in e1])
    anchor=paragraph_after(doc,anchor,"Таблиця 3.2 — Порівняння класичних методів на географічній мережі з 50 вузлів, λ = 0,7",center=True)
    anchor=figure_after(doc,anchor,ASSETS/"figure_3_4.png","Рисунок 3.4 — Залежність MLU від рівня навантаження")

    e3=[]
    for share in (10,20,30):
        rs=[r for r in ROWS if r["experiment"] == "E3" and r["scenario"] in (f"E3_random{share}_base", f"E3_random{share}_M7_P10")]
        for r in sorted([x for x in rs if x["method"] in ("M1","M6","M7","M8")],key=lambda x:x["method"]):
            e3.append([f"{share}%",r["method"]+(" (P=10)" if r["method"]=="M7" else ""),num(r["UTN"],3),num(float(r["UTP"])*100,1),num(float(r["reach"])*100,1),num(r["stretch"],2)])
    p=replace_start(doc,"⟦E3.","E3 — довіра за малого навантаження (λ = 0,3). Зі зростанням частки недовірених вузлів UTN базового M1 зростав від 0,236 до 0,742. M6 давав UTN = 0, але за 30% недовірених вузлів його досяжність знизилася до 89,1%. M7 з P = 10 і M8 різко зменшували UTN, але збільшували довжину маршрутів; за 20% недовірених M8 мав stretch 1,17.")
    anchor=p._p; anchor=add_table_after(doc,anchor,["p","Метод","UTN","UTP, %","Досяжність, %","Stretch"],e3); anchor=paragraph_after(doc,anchor,"Таблиця 3.3 — Вплив випадкової недовіри на маршрутизацію, λ = 0,3",center=True); anchor=figure_after(doc,anchor,ASSETS/"figure_3_5.png","Рисунок 3.5 — UTN залежно від частки недовірених вузлів")

    e5=sorted(by("E5",("random20_hotspot_lam0.9",)),key=lambda r:r["method"])
    p=replace_start(doc,"⟦E4–E5.","E4–E5 — перевантаження та довіра. Найнаочнішим виявився сценарій hotspot, Random 20%, λ = 0,9. M5 мав найнижчий MLU, але, як і класичні методи, не уникав недовірених вузлів. Методи M6–M8 майже усували UTS, однак переносили потоки на меншу кількість каналів і тому збільшували MLU. Отже, результати підтверджують компроміс між довірою та балансуванням навантаження.")
    anchor=p._p; anchor=add_table_after(doc,anchor,["Метод","MLU","p95","Перевантажений трафік, %","UTS, %","Досяжність, %"],[[r["method"],num(r["MLU"]),num(r["util_p95"]),num(float(r["overloaded_flow_share"])*100,1),num(float(r["UTS"])*100,1),num(float(r["reach"])*100,1)] for r in e5]); anchor=paragraph_after(doc,anchor,"Таблиця 3.4 — Довіра й hotspot-навантаження: Random 20%, λ = 0,9",center=True); anchor=figure_after(doc,anchor,ASSETS/"figure_3_6.png","Рисунок 3.6 — Компроміс між трафіком через недовірені вузли та MLU")

    p=replace_start(doc,"⟦E6.","E6 — масштабування. Час розрахунку зростав із розміром мережі. Найбільша вартість характерна для M5: на 200 вузлах його середній час становив близько 8 945 мс, тоді як класичний M1 — близько 664 мс. Це відповідає послідовному перерозрахунку маршрутів для потоків у M5.")
    anchor=p._p; anchor=figure_after(doc,anchor,ASSETS/"figure_3_7.png","Рисунок 3.7 — Час розрахунку залежно від кількості вузлів")

    changed={"M1":0,"M6":754,"M7":436,"M8":436}; before_h=3.2914285714; after={"M1":(3.2914285714,1.0,0.4420408163),"M6":(3.4110898662,0.8538775510,0.0),"M7":(3.4677551020,1.0,0.1795918367),"M8":(3.4677551020,1.0,0.1795918367)}
    e7=[[m,str(changed[m]),num(changed[m]/(50*49)*100,1),num(after[m][0],2),num(after[m][1]*100,1),num(after[m][2],3)] for m in ("M1","M6","M7","M8")]
    p=replace_start(doc,"⟦E7.","E7 — зміна довіри. Після визнання зони радіуса 2 недовіреною M1 не змінив жодного запису, оскільки не враховує довіру. M6 змінив 754 із 2450 записів (30,8%) і втратив частину досяжності. M7 та M8 змінили по 436 записів (17,8%); їхня середня довжина маршруту зросла з 3,29 до 3,47 хопу.")
    anchor=p._p; anchor=add_table_after(doc,anchor,["Метод","Змінено записів","Зміна, %","Хопи після","Досяжність, %","UTN після"],e7); anchor=paragraph_after(doc,anchor,"Таблиця 3.5 — Вплив зміни довіри на таблиці маршрутизації",center=True)

    summary=[["M1","погано (UTS 40,0%)","добре","середньо","100%","дуже добра","низька"],["M2–M4","погано","добре/середньо","середньо","100%","дуже добра","низька"],["M5","погано","добре","добре (MLU 0,48)","100%","дуже добра","висока"],["M6","добре (UTN 0)","середньо","погано","89,1% за p=30%","слабка","низька"],["M7","добре","середньо","погано","100%","середня","низька"],["M8","добре","середньо","погано","100%","середня","низька"]]
    p=replace_start(doc,"⟦Підсумкова таблиця", "Підсумкове порівняння методів наведено в таблиці 3.6. Оцінки є відносними та узагальнюють результати серій E3, E5 і E7.")
    anchor=p._p; anchor=add_table_after(doc,anchor,["Метод","Довіра","Довжина","Навантаження","Досяжність","Стабільність","Складність"],summary); anchor=paragraph_after(doc,anchor,"Таблиця 3.6 — Узагальнене порівняння методів",center=True)

    replace_start(doc,"⟦Підсумок:","У розділі підтверджено відтворення ключових маршрутів зі статті [1] для сценаріїв A і B. На випадковій довірі методи M6–M8 радикально зменшили кількість недовірених транзитних вузлів, але ціною довших маршрутів і, для M6, втрати досяжності. M5 найкраще розвантажував мережу, проте не контролював довіру. Отже, вибір методу повинен визначатися пріоритетом: M5 — для балансування, M8 — для довіреного маршруту з повною досяжністю, M6 — лише за потреби жорсткої заборони недовіреного транзиту.")
    replace_start(doc,"Рекомендації щодо вибору методу.","Рекомендації щодо вибору методу. Якщо недовірених вузлів немає, достатньо M1–M4, а за ризику перевантаження доцільно застосовувати M5. За наявності недовірених вузлів основним вибором є M8; M7 доречний, коли потрібно налаштовувати компроміс штрафом P. M6 слід використовувати тільки тоді, коли транзит через недовірені вузли неприпустимий і допустима втрата досяжності.")
    replace_start(doc,"⟦Один абзац", "У роботі реалізовано та порівняно вісім методів маршрутизації для мережі з бінарною моделлю довіри. Перевірки коректності підтвердили базові властивості: M7 з P = 0 збігається з M1, M7 з великим P — з M8, а M6 не використовує недовірені транзитні вузли. Експерименти показали, що M5 зменшив MLU з 0,70 до 0,48 за λ = 0,7, тоді як M8 при 20% випадкової недовіри зменшив UTN з 0,492 до 0,014, але збільшив stretch до 1,17. M6 забезпечив UTN = 0, однак за 30% недовірених вузлів досяжність знизилася до 89,1%. Рекомендовано застосовувати M5 для інженерії трафіку, M8 — для довіреного маршруту з повною досяжністю, а M6 — для жорсткої політики ізоляції за контролю досяжності. Обмеження дослідження пов’язані з імітаційною моделлю, бінарною довірою та залежністю результатів від топології; подальша робота може поєднати trust-aware і load-aware критерії в одному алгоритмі.")
    replace_start(doc,"⟦А. Псевдокод", "Додаток А містить псевдокод методів M1–M8, додаток Б — структуру ключових модулів програмного засобу, додаток В — сценарії та дерева маршрутів для прикладів зі статті [1], додаток Г — файл results.csv і додаткові графіки, а додаток Д — інструкцію запуску дашборду. Електронні матеріали передано разом із роботою у папці agent_handoff.")
    # Remove all residual placeholder brackets if any.
    for p in doc.paragraphs:
        if "⟦" in p.text:
            p.text=p.text.replace("⟦","").replace("⟧","")
    doc.save(OUT)
    print(OUT)


if __name__ == "__main__": fill()
