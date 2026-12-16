# Помічник вибору методу маршрутизації

Веб-застосунок на FastAPI: користувач будує або завантажує мережу, позначає недовірені вузли, задає трафік,
обирає методи маршрутизації M1–M8 і отримує загальну оцінку 0–100 (літери F–A+), графіки, таблицю й текстові висновки.
Усі числа рахуються під час роботи; готових результатів у коді немає.

## Запуск

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload                           # http://127.0.0.1:8000
```

Docker: `docker build -t routing-helper . && docker run -p 8000:8000 -v rh-data:/data routing-helper`

Змінні середовища: `ROUTING_DATA_DIR` (де лежить `history.db`, за замовчуванням `./data`),
`ROUTING_MAX_NODES` (ліміт вузлів в інтерфейсі, за замовчуванням 200).
Інтернет не потрібен: шрифт IBM Plex Sans (`woff2`) та ECharts лежать у `app/static`.

## Тести

```bash
pip install -r requirements-dev.txt
pytest                      # 69 тестів ядра, API, імпорту, висновків, глосарія
playwright install chromium
pytest -m ui                # 7 тестів інтерфейсу в Chromium
python scripts/screenshots.py   # скріншоти кроків у docs/screenshots
```

Інтерфейсні тести перевіряють, зокрема, що в кожному полі є значок ⓘ, що кожен запис `glossary.uk.json`
реально показується в інтерфейсі, що експорт PNG/SVG/CSV/HTML віддає справжні файли і що на ширині 1024 px немає горизонтальної прокрутки.

## Структура

```
app/
  main.py            маршрути API, статика
  scenario.py        pydantic-моделі сценарію, перевірка з українськими повідомленнями
  analysis.py        повтори, масштабування λ, оцінки, довірчі інтервали, кеш M5
  insights.py        висновки за шаблонами (без LLM)
  sweep.py           залежність показника від λ / частки недовірених / штрафу P
  whatif.py          режим «Що, якщо» (зміни в таблицях маршрутизації)
  routes_view.py     дерево шляхів від кореня, статуси довіри, різниця з еталоном
  importers.py       CSV, GraphML (Topology Zoo), CSV потоків, JSON сценарію
  jobs.py            фонові завдання з прогресом (GET /api/jobs/{id})
  history.py         історія аналізів у SQLite
  glossary.uk.json   єдине джерело підказок ⓘ і сторінки «Довідник» (68 записів)
  templates/         шаблони мереж (index.json + csv)
  core/              граф і генератори, методи M1–M8, показники, критерії та оцінка
  static/            index.html, css/, js/ (ES-модулі без збірки), fonts/, vendor/echarts
tests/  scripts/  docs/screenshots/
```

## API

| Метод | Адреса | Призначення |
|---|---|---|
| POST | `/api/scenario/validate` | перевірка сценарію: `{ok, errors[], warnings[]}` |
| POST | `/api/analyze` | розрахунок (`background:true` → `job_id`) |
| POST | `/api/sweep` | графік залежності від параметра (так само, можна у фоні) |
| GET | `/api/jobs/{id}` | статус і прогрес фонового завдання |
| POST | `/api/routes` · `/api/whatif` | маршрути від кореня · «Що, якщо» |
| POST | `/api/network/generate` · `/api/trust/tool` | генерація мережі · зона / випадкові / найвпливовіші вузли |
| POST | `/api/import` | CSV / GraphML / JSON сценарію / CSV потоків |
| GET | `/api/templates[/{id}]` · `/api/glossary` | шаблони · глосарій |
| GET/POST/PATCH/DELETE | `/api/history…` | історія, дублювання, перейменування |
