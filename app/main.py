"""FastAPI-застосунок «Помічник вибору методу маршрутизації»."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Literal, Optional

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from . import history, importers, sweep as sweep_mod, whatif as whatif_mod
from .analysis import analyze
from .core.graph import generate
from .core import trust as trust_mod
from .jobs import jobs
from .routes_view import routes_view
from .scenario import (MAX_NODES, Scenario, ScenarioError, build_network, network_from_generated,
                       parse_scenario, pydantic_errors, validate)

BASE = Path(__file__).resolve().parent
app = FastAPI(title="Помічник вибору методу маршрутизації", version="1.0")


@app.exception_handler(ScenarioError)
async def _scenario_error(_: Request, exc: ScenarioError):
    return JSONResponse({"errors": exc.errors}, status_code=422)


@app.exception_handler(importers.ImportErrorUA)
async def _import_error(_: Request, exc: importers.ImportErrorUA):
    return JSONResponse({"errors": [exc.to_dict() | {"field": "file"}]}, status_code=422)


@app.exception_handler(ValueError)
async def _value_error(_: Request, exc: ValueError):
    return JSONResponse({"errors": [{"field": "", "message": str(exc)}]}, status_code=422)


@app.exception_handler(RequestValidationError)
async def _req_error(_: Request, exc: RequestValidationError):
    errs = []
    for er in exc.errors():
        t = er["type"]
        ctx = er.get("ctx", {})
        msg = {"missing": "Поле обовʼязкове", "literal_error": "Недопустиме значення"}.get(t, "Некоректне значення")
        if t == "greater_than":
            msg = f"Значення має бути більшим за {ctx.get('gt')}"
        errs.append({"field": ".".join(str(x) for x in er["loc"] if x != "body"), "message": msg})
    return JSONResponse({"errors": errs}, status_code=422)


# ---------- моделі запитів ----------
class AnalyzeReq(BaseModel):
    scenario: dict
    background: bool = False


class SweepReq(BaseModel):
    scenario: dict
    axis: Literal["lambda", "untrusted_share", "penalty"] = "lambda"
    metric: str = "score"
    start: float
    stop: float
    points: int = Field(6, ge=2, le=30)
    background: bool = False


class RoutesReq(BaseModel):
    scenario: dict
    method: str
    root: int
    compare: bool = False


class WhatIfReq(BaseModel):
    scenario: dict
    nodes: list[int]


class GenerateReq(BaseModel):
    kind: Literal["geo", "er", "ba"] = "geo"
    n: int = Field(30, ge=3)
    seed: int = 1


class TrustToolReq(BaseModel):
    network: dict
    tool: Literal["zone", "random", "random_zone", "centrality", "clear"]
    center: Optional[int] = None
    radius: int = Field(1, ge=0, le=5)
    share: float = Field(20, ge=0, le=100)
    seed: int = 1
    count: Optional[int] = Field(None, ge=0)
    percent: Optional[float] = Field(None, ge=0, le=100)


class SaveReq(BaseModel):
    name: str = "Без назви"
    scenario: dict
    result: dict


class RenameReq(BaseModel):
    name: str


def _scn(data) -> Scenario:
    return parse_scenario(data)


def _run(fn, background):
    if background:
        return {"job_id": jobs.submit(fn)}
    return {"result": fn(None)}


# ---------- API ----------
@app.get("/api/health")
def health():
    return {"ok": True, "max_nodes": MAX_NODES}


@app.get("/api/glossary")
def glossary():
    return json.loads((BASE / "glossary.uk.json").read_text(encoding="utf-8"))


@app.post("/api/scenario/validate")
def api_validate(body: dict):
    return validate(body)


@app.post("/api/network/generate")
def api_generate(req: GenerateReq):
    if req.n > MAX_NODES:
        raise ValueError(f"Інтерфейс працює до {MAX_NODES} вузлів")
    net = generate(req.kind, req.n, req.seed)
    return {**network_from_generated(net), "generator": req.model_dump(), "warnings": []}


@app.post("/api/trust/tool")
def api_trust(req: TrustToolReq):
    scn = parse_scenario({"network": req.network})
    net, idx = build_network(scn)
    ids = [x.id for x in scn.network.nodes]
    if req.tool == "clear":
        sel = []
    elif req.tool == "random":
        sel = trust_mod.random_untrusted(net, req.share, req.seed)
    elif req.tool == "random_zone":
        sel = trust_mod.random_zone(net, req.radius, req.seed)
    elif req.tool == "zone":
        if req.center is None or req.center not in idx:
            raise ValueError("Оберіть вузол — центр зони")
        sel = trust_mod.zone(net, idx[req.center], req.radius)
    else:
        k = req.count if req.count is not None else trust_mod.count_from_percent(net.n, req.percent or 10)
        sel = trust_mod.by_centrality(net, k)
    return {"untrusted": [ids[i] for i in sel]}


@app.post("/api/import")
async def api_import(file: UploadFile = File(...), kind: str = Form("network"), labels: str = Form("[]")):
    raw = await file.read()
    if len(raw) > 5_000_000:
        raise ValueError("Файл завеликий (понад 5 МБ)")
    res = importers.detect_and_parse(file.filename or "", raw, kind, json.loads(labels))
    if res["kind"] == "network" and len(res["nodes"]) > MAX_NODES:
        raise ValueError(f"У мережі {len(res['nodes'])} вузлів; інтерфейс працює до {MAX_NODES}")
    return res


@app.get("/api/templates")
def templates():
    d = BASE / "templates"
    items = json.loads((d / "index.json").read_text(encoding="utf-8"))
    return [{k: v for k, v in it.items() if k != "file"} for it in items if (d / it["file"]).exists()]


@app.get("/api/templates/{tid}")
def template(tid: str):
    d = BASE / "templates"
    for it in json.loads((d / "index.json").read_text(encoding="utf-8")):
        if it["id"] == tid and (d / it["file"]).exists():
            res = {"kind": "network", **importers.parse_network_csv((d / it["file"]).read_bytes())}
            pos_file = d / (Path(it["file"]).stem + "_positions.csv")
            if pos_file.exists():
                importers.apply_positions(res, pos_file.read_bytes())
            return res
    raise HTTPException(404, "Шаблон не знайдено")


@app.post("/api/analyze")
def api_analyze(req: AnalyzeReq):
    scn = _scn(req.scenario)
    return _run(lambda p: analyze(scn, p), req.background)


@app.post("/api/sweep")
def api_sweep(req: SweepReq):
    scn = _scn(req.scenario)
    return _run(lambda p: sweep_mod.sweep(scn, req.axis, req.metric, req.start, req.stop, req.points, p),
                req.background)


@app.get("/api/jobs/{jid}")
def api_job(jid: str):
    j = jobs.get(jid)
    if not j:
        raise HTTPException(404, "Завдання не знайдено")
    return j


@app.post("/api/routes")
def api_routes(req: RoutesReq):
    return routes_view(_scn(req.scenario), req.method, req.root, req.compare)


@app.post("/api/whatif")
def api_whatif(req: WhatIfReq):
    return whatif_mod.whatif(_scn(req.scenario), req.nodes)


@app.get("/api/history")
def api_history():
    return history.list_all()


@app.post("/api/history")
def api_history_save(req: SaveReq):
    return history.save(req.name, req.scenario, req.result)


@app.get("/api/history/{hid}")
def api_history_get(hid: int):
    r = history.get(hid)
    if not r:
        raise HTTPException(404, "Запис не знайдено")
    return r


@app.delete("/api/history/{hid}")
def api_history_delete(hid: int):
    if not history.delete(hid):
        raise HTTPException(404, "Запис не знайдено")
    return {"ok": True}


@app.post("/api/history/{hid}/duplicate")
def api_history_dup(hid: int):
    r = history.duplicate(hid)
    if not r:
        raise HTTPException(404, "Запис не знайдено")
    return r


@app.patch("/api/history/{hid}")
def api_history_rename(hid: int, req: RenameReq):
    if not history.rename(hid, req.name.strip() or "Без назви"):
        raise HTTPException(404, "Запис не знайдено")
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(BASE / "static" / "index.html")


app.mount("/", StaticFiles(directory=BASE / "static"), name="static")
