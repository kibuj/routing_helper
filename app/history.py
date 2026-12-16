"""Історія аналізів у SQLite (один файл; переживає очищення кешу браузера)."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

_lock = threading.Lock()


def db_path() -> Path:
    d = Path(os.environ.get("ROUTING_DATA_DIR", Path(__file__).resolve().parent.parent / "data"))
    d.mkdir(parents=True, exist_ok=True)
    return d / "history.db"


def _conn():
    c = sqlite3.connect(db_path())
    c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS analyses(
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, created_at TEXT NOT NULL,
        methods TEXT NOT NULL, best TEXT, best_score REAL, scenario TEXT NOT NULL, result TEXT NOT NULL)""")
    return c


def _row(r, full=False):
    d = {"id": r["id"], "name": r["name"], "created_at": r["created_at"], "methods": json.loads(r["methods"]),
         "best": r["best"], "best_score": r["best_score"]}
    if full:
        d["scenario"] = json.loads(r["scenario"])
        d["result"] = json.loads(r["result"])
    return d


def save(name: str, scenario: dict, result: dict) -> dict:
    best = result["ranked"][0]
    with _lock, _conn() as c:
        cur = c.execute(
            "INSERT INTO analyses(name,created_at,methods,best,best_score,scenario,result) VALUES(?,?,?,?,?,?,?)",
            (name or "Без назви", datetime.now(timezone.utc).isoformat(timespec="seconds"),
             json.dumps(result["selected"]), best, result["methods"][best]["score"]["mean"],
             json.dumps(scenario, ensure_ascii=False), json.dumps(result, ensure_ascii=False)))
        return _row(c.execute("SELECT * FROM analyses WHERE id=?", (cur.lastrowid,)).fetchone())


def list_all():
    with _lock, _conn() as c:
        return [_row(r) for r in c.execute("SELECT * FROM analyses ORDER BY id DESC")]


def get(i: int):
    with _lock, _conn() as c:
        r = c.execute("SELECT * FROM analyses WHERE id=?", (i,)).fetchone()
        return _row(r, True) if r else None


def delete(i: int) -> bool:
    with _lock, _conn() as c:
        return c.execute("DELETE FROM analyses WHERE id=?", (i,)).rowcount > 0


def duplicate(i: int):
    r = get(i)
    if not r:
        return None
    return save(r["name"] + " (копія)", r["scenario"], r["result"])


def rename(i: int, name: str) -> bool:
    with _lock, _conn() as c:
        return c.execute("UPDATE analyses SET name=? WHERE id=?", (name, i)).rowcount > 0
