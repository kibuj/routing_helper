"""Сценарій аналізу: pydantic-моделі, змістова перевірка (українські повідомлення) і побудова ядра."""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Literal, Optional

from pydantic import BaseModel, Field, ValidationError

from .core.graph import Edge, Network, generate
from .core.routing import METHODS
from .core.traffic import build_flows
from .core.trust import random_untrusted, random_zone

MAX_NODES = int(os.environ.get("ROUTING_MAX_NODES", "200"))
MIN_NODES = 3


class NodeIn(BaseModel):
    id: int
    x: float = 0.5
    y: float = 0.5
    label: Optional[str] = None


class EdgeIn(BaseModel):
    a: int
    b: int
    delay: float = Field(1.0, gt=0)
    capacity: float = Field(1.0, gt=0)


class GeneratorIn(BaseModel):
    kind: Literal["geo", "er", "ba"] = "geo"
    n: int = Field(30, ge=MIN_NODES)
    seed: int = 1


class NetworkIn(BaseModel):
    nodes: list[NodeIn] = []
    edges: list[EdgeIn] = []
    generator: Optional[GeneratorIn] = None


class TrustIn(BaseModel):
    untrusted: list[int] = []
    random_share: Optional[float] = Field(None, ge=0, le=100)
    random_zone: Optional[int] = Field(None, ge=0, le=5)  # радіус зони навколо випадкового вузла


class FlowIn(BaseModel):
    src: int
    dst: int
    volume: float = Field(1.0, gt=0)


class TrafficIn(BaseModel):
    model: Literal["uniform", "gravity", "hotspot", "custom"] = "uniform"
    hotspot: Optional[int] = None
    hotspot_share: float = Field(50.0, ge=1, le=95)
    flows: list[FlowIn] = []
    load: float = Field(0.7, gt=0, le=1.5)
    absolute: bool = False


class ParamsIn(BaseModel):
    penalty: float = Field(10.0, ge=0, le=100)
    beta: float = Field(2.0, ge=0, le=10)
    cref: Optional[float] = Field(None, gt=0)


class WeightsIn(BaseModel):
    trust: int = Field(3, ge=0, le=5)
    length: int = Field(3, ge=0, le=5)
    load: int = Field(3, ge=0, le=5)
    reach: int = Field(3, ge=0, le=5)
    stability: int = Field(3, ge=0, le=5)


class WhatIfIn(BaseModel):
    untrusted: list[int] = []


class Scenario(BaseModel):
    name: str = "Без назви"
    network: NetworkIn
    trust: TrustIn = TrustIn()
    traffic: TrafficIn = TrafficIn()
    methods: list[str] = ["M1", "M8"]
    params: ParamsIn = ParamsIn()
    reference: str = "M1"
    weights: WeightsIn = WeightsIn()
    repeats: int = Field(1, ge=1, le=100)
    seed: int = 1
    vary_network: bool = False
    whatif: Optional[WhatIfIn] = None


class ScenarioError(Exception):
    def __init__(self, errors):
        super().__init__("; ".join(e["message"] for e in errors))
        self.errors = errors


_PYD = {
    "missing": "Поле обовʼязкове",
    "literal_error": "Недопустиме значення",
    "int_parsing": "Очікується ціле число",
    "float_parsing": "Очікується число",
    "int_type": "Очікується ціле число",
    "float_type": "Очікується число",
    "string_type": "Очікується текст",
    "list_type": "Очікується список",
}


def pydantic_errors(exc: ValidationError):
    out = []
    for er in exc.errors():
        t = er["type"]
        ctx = er.get("ctx", {})
        if t == "greater_than":
            msg = f"Значення має бути більшим за {ctx.get('gt')}"
        elif t == "greater_than_equal":
            msg = f"Значення має бути не меншим за {ctx.get('ge')}"
        elif t == "less_than_equal":
            msg = f"Значення має бути не більшим за {ctx.get('le')}"
        else:
            msg = _PYD.get(t, "Некоректне значення")
        loc = [str(x) for x in er["loc"] if x != "body"]
        out.append({"field": ".".join(loc), "message": msg})
    return out


def parse_scenario(data) -> Scenario:
    try:
        return Scenario.model_validate(data)
    except ValidationError as exc:
        raise ScenarioError(pydantic_errors(exc)) from None


def check(scn: Scenario):
    """Змістова перевірка. Повертає (помилки, попередження)."""
    errs, warns = [], []

    def err(field, msg):
        errs.append({"field": field, "message": msg})

    nodes = scn.network.nodes
    ids = [x.id for x in nodes]
    idset = set(ids)
    if len(nodes) < MIN_NODES:
        err("network.nodes", f"У мережі має бути щонайменше {MIN_NODES} вузли")
    if len(nodes) > MAX_NODES:
        err("network.nodes", f"Інтерфейс працює до {MAX_NODES} вузлів; для більших мереж скористайтеся скриптом")
    if len(idset) != len(ids):
        err("network.nodes", "Ідентифікатори вузлів мають бути унікальними")
    seen = set()
    for i, e in enumerate(scn.network.edges):
        if e.a not in idset or e.b not in idset:
            err(f"network.edges.{i}", "Канал веде до вузла, якого немає в мережі")
        elif e.a == e.b:
            err(f"network.edges.{i}", "Канал не може сполучати вузол із самим собою")
        else:
            key = (min(e.a, e.b), max(e.a, e.b))
            if key in seen:
                err(f"network.edges.{i}", "Такий канал уже є")
            seen.add(key)
    for u in scn.trust.untrusted:
        if u not in idset:
            err("trust.untrusted", f"Недовіреного вузла {u} немає в мережі")
    for u in (scn.whatif.untrusted if scn.whatif else []):
        if u not in idset:
            err("whatif.untrusted", f"Вузла {u} немає в мережі")
    tr = scn.traffic
    if tr.model == "hotspot" and tr.hotspot is not None and tr.hotspot not in idset:
        err("traffic.hotspot", "Вузла-призначення немає в мережі")
    if tr.model == "custom":
        if not tr.flows:
            err("traffic.flows", "Додайте хоча б один потік або оберіть іншу модель трафіку")
        for i, f in enumerate(tr.flows):
            if f.src not in idset or f.dst not in idset:
                err(f"traffic.flows.{i}", "Потік посилається на вузол, якого немає в мережі")
            elif f.src == f.dst:
                err(f"traffic.flows.{i}", "Відправник і отримувач збігаються")
    if tr.absolute and tr.model != "custom":
        err("traffic.absolute", "Абсолютні обсяги доступні лише для власних потоків")
    for m in scn.methods:
        if m not in METHODS:
            err("methods", f"Невідомий метод {m}")
    if not scn.methods:
        err("methods", "Оберіть хоча б один метод")
    if scn.reference not in METHODS:
        err("reference", "Невідомий метод-еталон")
    active = ["trust", "length", "load", "reach"] + (["stability"] if scn.whatif else [])
    if all(getattr(scn.weights, k) == 0 for k in active):
        err("weights", "Усі ваги дорівнюють нулю: залиште хоча б один критерій")
    if scn.vary_network and tr.model == "custom":
        err("vary_network", "Нову мережу для кожного повтору не можна поєднати з власними потоками")
    if not errs:
        net, _ = build_network(scn)
        if not net.is_connected():
            warns.append("Мережа незв’язна: деякі пари вузлів у принципі недосяжні для будь-якого методу.")
        if not scn.trust.untrusted and scn.trust.random_share in (None, 0) and scn.trust.random_zone is None:
            warns.append("Недовірених вузлів немає: оцінка «Безпека» буде однаковою для всіх методів.")
    return errs, warns


def validate(data):
    """Повна перевірка JSON-сценарію. Повертає {ok, errors, warnings}."""
    try:
        scn = Scenario.model_validate(data)
    except ValidationError as exc:
        return {"ok": False, "errors": pydantic_errors(exc), "warnings": []}
    errs, warns = check(scn)
    return {"ok": not errs, "errors": errs, "warnings": warns}


def require_valid(scn: Scenario):
    errs, _ = check(scn)
    if errs:
        raise ScenarioError(errs)


@dataclass
class Instance:
    net: Network
    ids: list  # індекс -> id вузла
    untrusted: set  # індекси
    flows: list  # (s, t, vol) за індексами


def build_network(scn: Scenario):
    ids = [x.id for x in scn.network.nodes]
    idx = {v: i for i, v in enumerate(ids)}
    edges = [Edge(idx[e.a], idx[e.b], e.delay, e.capacity) for e in scn.network.edges]
    pos = [(x.x, x.y) for x in scn.network.nodes]
    labels = [x.label or str(x.id + 1) for x in scn.network.nodes]
    return Network(len(ids), edges, pos, labels), idx


def network_from_generated(net: Network):
    return {
        "nodes": [{"id": i, "x": net.pos[i][0], "y": net.pos[i][1], "label": str(i + 1)} for i in range(net.n)],
        "edges": [{"a": e.a, "b": e.b, "delay": e.delay, "capacity": e.cap} for e in net.edges],
    }


def has_random(scn: Scenario) -> bool:
    return scn.trust.random_share is not None or scn.trust.random_zone is not None


def materialize(scn: Scenario, rep: int = 0) -> Instance:
    if rep > 0 and has_random(scn) and scn.vary_network and scn.network.generator:
        g = scn.network.generator
        gen = generate(g.kind, g.n, g.seed + rep)
        data = network_from_generated(gen)
        scn = scn.model_copy(update={"network": NetworkIn(**data, generator=g)})
    net, idx = build_network(scn)
    ids = [x.id for x in scn.network.nodes]
    if scn.trust.random_share is not None:
        un = set(random_untrusted(net, scn.trust.random_share, scn.seed + rep))
    elif scn.trust.random_zone is not None:
        un = set(random_zone(net, scn.trust.random_zone, scn.seed + rep))
    else:
        un = {idx[u] for u in scn.trust.untrusted}
    tr = scn.traffic
    custom = [(idx[f.src], idx[f.dst], f.volume) for f in tr.flows] if tr.model == "custom" else None
    hot = idx.get(tr.hotspot, 0) if tr.hotspot is not None else 0
    flows = build_flows(net, tr.model, hot, tr.hotspot_share, custom)
    return Instance(net, ids, un, flows)
