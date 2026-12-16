"""Фонові завдання з прогресом (довгі розрахунки)."""
from __future__ import annotations

import threading
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor

from .scenario import ScenarioError


class Jobs:
    def __init__(self, workers=2, keep=50):
        self._pool = ThreadPoolExecutor(max_workers=workers)
        self._jobs = {}
        self._lock = threading.Lock()
        self._keep = keep

    def submit(self, fn):
        jid = uuid.uuid4().hex[:12]
        job = {"id": jid, "status": "running", "done": 0, "total": 1, "result": None, "error": None}
        with self._lock:
            self._jobs[jid] = job
            while len(self._jobs) > self._keep:
                self._jobs.pop(next(iter(self._jobs)))

        def progress(done, total):
            job["done"], job["total"] = done, total

        def run():
            try:
                job["result"] = fn(progress)
                job["status"] = "done"
            except ScenarioError as e:
                job["error"] = {"errors": e.errors}
                job["status"] = "error"
            except Exception as e:  # noqa: BLE001
                job["error"] = {"errors": [{"field": "", "message": str(e) or "Помилка розрахунку"}]}
                job["status"] = "error"
                traceback.print_exc()

        self._pool.submit(run)
        return jid

    def get(self, jid):
        job = self._jobs.get(jid)
        if not job:
            return None
        return {k: job[k] for k in ("id", "status", "done", "total", "result", "error")}


jobs = Jobs()
