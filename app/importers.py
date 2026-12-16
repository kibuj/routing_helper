"""Імпорт мережі (CSV, GraphML), потоків (CSV) і сценарію (JSON) із зрозумілими помилками."""
from __future__ import annotations

import csv
import io
import json
import math
import re
import xml.etree.ElementTree as ET

from .core.graph import Edge, Network, spring_layout, normalize_pos
from .scenario import ScenarioError, parse_scenario


class ImportErrorUA(ValueError):
    def __init__(self, message, line=None, column=None):
        self.message, self.line, self.column = message, line, column
        where = ""
        if line is not None:
            where = f"Рядок {line}" + (f", стовпець «{column}»" if column else "") + ": "
        super().__init__(where + message)

    def to_dict(self):
        return {"message": str(self), "line": self.line, "column": self.column}


def _decode(raw) -> str:
    if isinstance(raw, bytes):
        for enc in ("utf-8-sig", "cp1251"):
            try:
                return raw.decode(enc)
            except UnicodeDecodeError:
                continue
        raise ImportErrorUA("Не вдалося визначити кодування файлу (очікується UTF-8)")
    return raw.lstrip("\ufeff")


def _finish(labels, edges, coords=None):
    """labels: список підписів; edges: [(a, b, delay, cap)] за індексами; повертає dict мережі."""
    n = len(labels)
    warnings = []
    pairs = [(a, b) for a, b, _, _ in edges]
    if coords and len(coords) == n:
        pos = normalize_pos(coords)
    else:
        pos = spring_layout(n, pairs, seed=1)
    net = Network(n, [Edge(a, b, d, c) for a, b, d, c in edges], pos, labels)
    if not net.is_connected():
        k = len(net.components())
        warnings.append(f"Мережа незв’язна: {k} окремих частин. Деякі пари вузлів будуть недосяжні для будь-якого методу.")
    return {
        "nodes": [{"id": i, "x": pos[i][0], "y": pos[i][1], "label": labels[i]} for i in range(n)],
        "edges": [{"a": a, "b": b, "delay": d, "capacity": c} for a, b, d, c in edges],
        "warnings": warnings,
    }


def _num(value, line, column, what):
    try:
        x = float(str(value).replace(",", ".").strip())
    except ValueError:
        raise ImportErrorUA(f"«{value}» — не число", line, column) from None
    if not math.isfinite(x) or x <= 0:
        raise ImportErrorUA(f"{what} має бути додатним числом, а не «{value}»", line, column)
    return x


def parse_network_csv(raw):
    text = _decode(raw)
    rows = [(i + 1, ln) for i, ln in enumerate(text.splitlines()) if ln.strip() and not ln.lstrip().startswith("#")]
    if not rows:
        raise ImportErrorUA("Файл порожній")
    delim = ";" if rows[0][1].count(";") > rows[0][1].count(",") else ","
    header = [h.strip().lower() for h in next(csv.reader([rows[0][1]], delimiter=delim))]
    for need in ("a", "b"):
        if need not in header:
            raise ImportErrorUA(f"Немає обов’язкового стовпця «{need}». Очікуються стовпці a, b, delay, capacity",
                                rows[0][0], need)
    ia, ib = header.index("a"), header.index("b")
    idl = header.index("delay") if "delay" in header else None
    icp = header.index("capacity") if "capacity" in header else None
    labels, idx, edges, seen = [], {}, [], set()

    def node(name):
        if name not in idx:
            idx[name] = len(labels)
            labels.append(name)
        return idx[name]

    if len(rows) == 1:
        raise ImportErrorUA("У файлі немає жодного каналу")
    for line, ln in rows[1:]:
        cells = [c.strip() for c in next(csv.reader([ln], delimiter=delim))]
        for col, i in (("a", ia), ("b", ib)):
            if i >= len(cells) or not cells[i]:
                raise ImportErrorUA("порожнє значення", line, col)
        if a_b_same := (cells[ia] == cells[ib]):
            raise ImportErrorUA("канал сполучає вузол із самим собою", line)
        delay = _num(cells[idl], line, "delay", "Затримка") if idl is not None and idl < len(cells) else 1.0
        cap = _num(cells[icp], line, "capacity", "Ємність") if icp is not None and icp < len(cells) else 1.0
        a, b = node(cells[ia]), node(cells[ib])
        key = (min(a, b), max(a, b))
        if key in seen:
            raise ImportErrorUA(f"дублікат каналу {cells[ia]} — {cells[ib]}", line)
        seen.add(key)
        edges.append((key[0], key[1], delay, cap))
    if len(labels) < 3:
        raise ImportErrorUA("Потрібно щонайменше 3 вузли")
    # Рівнозначні шляхи розв'язуються за номером вузла, тому впорядковуємо вузли за підписом (A<B<…, 2<10):
    # результат не залежить від порядку рядків у файлі.
    order = sorted(range(len(labels)), key=lambda i: [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", labels[i])])
    new = {old: k for k, old in enumerate(order)}
    labels = [labels[i] for i in order]
    edges = [(min(new[a], new[b]), max(new[a], new[b]), d, c) for a, b, d, c in edges]
    return _finish(labels, edges)


def _tag(el):
    return el.tag.rsplit("}", 1)[-1]


def _haversine(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def parse_graphml(raw):
    text = _decode(raw)
    if not text.strip():
        raise ImportErrorUA("Файл порожній")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        line, col = e.position
        raise ImportErrorUA(f"некоректний XML ({e})", line) from None
    keys = {k.get("id"): (k.get("attr.name") or "").lower() for k in root.iter() if _tag(k) == "key"}
    graph = next((g for g in root.iter() if _tag(g) == "graph"), None)
    if graph is None:
        raise ImportErrorUA("У файлі немає елемента graph (очікується GraphML)")

    def data(el):
        return {keys.get(d.get("key"), d.get("key")): (d.text or "").strip() for d in el if _tag(d) == "data"}

    idx, labels, coords, warnings = {}, [], [], []
    for el in graph:
        if _tag(el) != "node":
            continue
        nid = el.get("id")
        if nid in idx:
            raise ImportErrorUA(f"дублікат вузла з id «{nid}»")
        d = data(el)
        idx[nid] = len(labels)
        labels.append(d.get("label") or nid)
        try:
            coords.append((float(d["latitude"]), float(d["longitude"])) if "latitude" in d and "longitude" in d else None)
        except ValueError:
            coords.append(None)
    if len(labels) < 3:
        raise ImportErrorUA("Потрібно щонайменше 3 вузли")
    edges, seen, dup, loops = [], set(), 0, 0
    for el in graph:
        if _tag(el) != "edge":
            continue
        s, t = el.get("source"), el.get("target")
        for ref in (s, t):
            if ref not in idx:
                raise ImportErrorUA(f"канал посилається на невідомий вузол «{ref}»")
        a, b = idx[s], idx[t]
        if a == b:
            loops += 1
            continue
        key = (min(a, b), max(a, b))
        if key in seen:
            dup += 1
            continue
        seen.add(key)
        d = data(el)
        cap = 1.0
        for k in ("capacity", "linkspeedraw"):
            if k in d:
                try:
                    v = float(d[k])
                except ValueError:
                    raise ImportErrorUA(f"ємність «{d[k]}» — не число") from None
                if v <= 0:
                    raise ImportErrorUA(f"ємність каналу {labels[a]} — {labels[b]} має бути додатною, а не «{d[k]}»")
                cap = v / 1e9 if k == "linkspeedraw" else v
        delay = 1.0
        if "delay" in d:
            delay = _num(d["delay"], None, None, "Затримка")
        elif coords[a] and coords[b]:
            delay = max(0.1, round(_haversine(*coords[a], *coords[b]) / 200.0, 2))
        edges.append((key[0], key[1], delay, cap))
    if not edges:
        raise ImportErrorUA("У файлі немає жодного каналу")
    if dup:
        warnings.append(f"Паралельні канали об’єднано: пропущено {dup}.")
    if loops:
        warnings.append(f"Петель пропущено: {loops}.")
    xy = None
    if all(c is not None for c in coords):
        xy = [(lon, -lat) for lat, lon in coords]
    res = _finish(labels, edges, xy)
    res["warnings"] = warnings + res["warnings"]
    return res


def parse_flows_csv(raw, labels):
    """labels: підписи вузлів поточної мережі (також приймаються номери id)."""
    text = _decode(raw)
    rows = [(i + 1, ln) for i, ln in enumerate(text.splitlines()) if ln.strip() and not ln.lstrip().startswith("#")]
    if not rows:
        raise ImportErrorUA("Файл порожній")
    delim = ";" if rows[0][1].count(";") > rows[0][1].count(",") else ","
    header = [h.strip().lower() for h in next(csv.reader([rows[0][1]], delimiter=delim))]
    alias = {"src": ("src", "from", "a", "source"), "dst": ("dst", "to", "b", "target"),
             "volume": ("volume", "vol", "amount")}
    pos = {}
    for k, names in alias.items():
        for nm in names:
            if nm in header:
                pos[k] = header.index(nm)
                break
        else:
            raise ImportErrorUA(f"Немає стовпця «{k}». Очікуються стовпці src, dst, volume", rows[0][0], k)
    by_label = {str(l): i for i, l in enumerate(labels)}
    flows = []
    for line, ln in rows[1:]:
        cells = [c.strip() for c in next(csv.reader([ln], delimiter=delim))]
        ids = []
        for k in ("src", "dst"):
            if pos[k] >= len(cells):
                raise ImportErrorUA("не вистачає значень", line, k)
            name = cells[pos[k]]
            if name not in by_label:
                raise ImportErrorUA(f"вузла «{name}» немає в мережі", line, k)
            ids.append(by_label[name])
        if ids[0] == ids[1]:
            raise ImportErrorUA("відправник і отримувач збігаються", line)
        if pos["volume"] >= len(cells):
            raise ImportErrorUA("не вистачає значення", line, "volume")
        flows.append({"src": ids[0], "dst": ids[1], "volume": _num(cells[pos["volume"]], line, "volume", "Обсяг")})
    if not flows:
        raise ImportErrorUA("У файлі немає жодного потоку")
    return flows


def parse_scenario_json(raw):
    text = _decode(raw)
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ImportErrorUA(f"некоректний JSON ({e.msg})", e.lineno, None) from None
    try:
        scn = parse_scenario(data)
    except ScenarioError as e:
        raise ImportErrorUA("; ".join(f"{x['field']}: {x['message']}" for x in e.errors)) from None
    return scn.model_dump()


def detect_and_parse(filename: str, raw: bytes, kind: str = "network", labels=None):
    name = (filename or "").lower()
    if kind == "flows":
        return {"kind": "flows", "flows": parse_flows_csv(raw, labels or [])}
    if kind == "scenario" or name.endswith(".json"):
        return {"kind": "scenario", "scenario": parse_scenario_json(raw)}
    if name.endswith(".graphml") or name.endswith(".xml"):
        return {"kind": "network", **parse_graphml(raw)}
    if name.endswith(".csv") or name.endswith(".txt"):
        return {"kind": "network", **parse_network_csv(raw)}
    raise ImportErrorUA("Підтримуються файли .csv, .graphml та .json")




def apply_positions(res, raw):
    """Накладає координати з файлу id,x,y (0..1) на мережу, розібрану з CSV."""
    text = _decode(raw)
    rows = list(csv.reader(text.splitlines()))
    if not rows or [h.strip().lower() for h in rows[0]] != ["id", "x", "y"]:
        raise ImportErrorUA("Файл позицій має починатися рядком id,x,y", 1)
    pos = {}
    for i, r in enumerate(rows[1:], start=2):
        if not r or not "".join(r).strip():
            continue
        try:
            pos[r[0].strip()] = (float(r[1]), float(r[2]))
        except (ValueError, IndexError):
            raise ImportErrorUA("очікується id,x,y з числами", i) from None
    lost = [n["label"] for n in res["nodes"] if n["label"] not in pos]
    if lost:
        raise ImportErrorUA("немає координат для вузлів: " + ", ".join(lost))
    for n in res["nodes"]:
        n["x"], n["y"] = pos[n["label"]]
    return res
