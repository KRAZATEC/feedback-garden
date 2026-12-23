import json
import logging
import os
import sqlite3
import threading
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, FastAPI, Header, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.exceptions import HTTPException

from .bench import provenance
from .engine import Behavior, Policy, Rate, RunConfig
from .storage import Conflict, Missing, Store, compare


class Intervention(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    tick: int = Field(ge=0)
    policy: Policy
    behavior: Behavior
    adaptive: bool
    epsilon: Rate
    penalty: Rate
    bonus: Rate
    shock: bool = False
    entry_interval: int | None = Field(None, ge=0, le=500)
    payout: int | None = Field(None, ge=0, le=1000000)
    fixed_cost: int | None = Field(None, ge=0, le=1000000)
    creator_cap: int | None = Field(None, ge=0, le=8)


class Pair(BaseModel):
    control: str
    treatment: str


def create_app(store=None, worker=True):
    db = store or Store()

    @asynccontextmanager
    async def lifespan(app):
        stop = threading.Event()

        def loop():
            while not stop.is_set():
                try:
                    if not db.work(stop=stop.is_set):
                        stop.wait(0.15)
                except sqlite3.OperationalError:
                    logging.exception("SQLite worker unavailable")
                    stop.wait(2)

        thread = threading.Thread(target=loop, daemon=True)
        app.state.thread = thread
        if worker:
            thread.start()
        yield
        stop.set()
        if worker:
            thread.join(3)

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)
    api = APIRouter(prefix="/api/v1")

    def error(status, message):
        return JSONResponse(
            {"code": status, "message": message, "request_id": uuid.uuid4().hex},
            status_code=status,
        )

    @app.middleware("http")
    async def guard(request, call_next):
        host = request.headers.get("host", "")
        if (
            host.split(":")[0] not in ("127.0.0.1", "localhost")
            or request.headers.get("origin", "http://" + host) != "http://" + host
            or request.headers.get("sec-fetch-site") == "cross-site"
        ):
            return error(403, "Local requests only")
        if request.method != "GET":
            if request.headers.get("x-garden") != "studio":
                return error(403, "Missing local request header")
            length = request.headers.get("content-length", "0")
            if (
                "transfer-encoding" in request.headers
                or not length.isdigit()
                or len(length) > 5
                or int(length) > 16384
            ):
                return error(413, "Body too large")
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        if request.method != "GET":
            logging.getLogger("uvicorn.error").info(
                json.dumps({"method": request.method, "status": response.status_code})
            )
        return response

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        return error(exc.status_code, str(exc.detail))

    @app.exception_handler(sqlite3.Error)
    async def storage_error(request, exc):
        return error(503, "Local storage unavailable")

    @app.exception_handler(Missing)
    @app.exception_handler(Conflict)
    @app.exception_handler(ValueError)
    @app.exception_handler(RequestValidationError)
    async def failure(request, exc):
        status = (
            404
            if isinstance(exc, Missing)
            else 409
            if isinstance(exc, Conflict)
            else 422
        )
        return error(
            status,
            exc.errors()[0]["msg"]
            if isinstance(exc, (RequestValidationError, ValidationError))
            else str(exc),
        )

    @app.get("/healthz")
    @app.get("/readyz")
    def health():
        if worker and hasattr(app.state, "thread") and not app.state.thread.is_alive():
            return error(503, "Worker unavailable")
        with db.db() as d:
            d.execute("select count(*) from jobs")
        return {"ok": True}

    @api.get("/experiments")
    def listing():
        return {
            "jobs": db.all(),
            "bytes": db.path.stat().st_size,
            "defaults": RunConfig(),
            "schema": RunConfig.model_json_schema(),
            "engine": provenance()["engine"],
        }

    @api.post("/experiments", status_code=201)
    def create(
        config: RunConfig,
        queue: bool = False,
        idempotency_key: str | None = Header(None),
    ):
        return db.create(config, key=idempotency_key, queue=queue)

    @api.post("/benchmarks", status_code=202)
    def sweep(economy: bool = False, idempotency_key: str | None = Header(None)):
        return db.create(
            RunConfig(economy=economy), kind="benchmark", key=idempotency_key
        )

    @api.get("/jobs/{id}")
    @api.get("/experiments/{id}")
    @api.get("/runs/{id}/status")
    def get(id: str):
        return db.get(id)

    @api.get("/runs/{id}/metrics")
    def metrics(
        id: str,
        first: int = Query(0, ge=0, le=500),
        last: int = Query(500, ge=0, le=500),
        cohort: int | None = Query(None, ge=0, le=11),
    ):
        if first > last:
            raise ValueError("Invalid tick range")
        series = [r for r in db.metrics(id) if first <= r["tick"] <= last]
        if cohort is None:
            return series
        if cohort >= db.get(id)["config"]["topics"]:
            raise ValueError("Unknown cohort")
        return [
            {"tick": r["tick"], "cohort": cohort, **r["cohorts"][cohort]}
            for r in series
        ]

    @api.get("/runs/{id}/snapshot")
    def snapshot(id: str, tick: int | None = None):
        return db.frame(id, tick)

    @api.get("/runs/{id}/events")
    def events(id: str, tick: int, cursor: int = 0, user: int | None = None):
        data = db.frame(id, tick).get("events", [])
        return [e for e in data if user is None or e["user"] == user][
            max(0, cursor) : max(0, cursor) + 100
        ]

    @api.get("/runs/{id}/network")
    def network(
        id: str,
        tick: int,
        cursor: int = Query(0, ge=0),
        limit: int = Query(2400, ge=1, le=2400),
    ):
        f = db.frame(id, tick)
        if "state" not in f:
            raise Missing("No network")
        items = {i[0]: i for i in f["state"]["catalog"]}
        return [
            [e["user"], *items[item][1:3], pos == e["choice"]]
            for e in f["events"]
            for pos, item in enumerate(e["items"])
        ][cursor : cursor + limit]

    @api.post("/runs/{id}/fork", status_code=202)
    def fork(id: str, data: Intervention, idempotency_key: str | None = Header(None)):
        job = db.get(id)
        if job["kind"] != "simulation" or data.tick < job["start"]:
            raise Conflict("Invalid checkpoint")
        changes = data.model_dump(exclude={"tick", "shock"}, exclude_none=True)
        if data.shock:
            changes["shock"] = data.tick + 1
        return db.create(
            RunConfig.model_validate_json(json.dumps(job["config"])).change(**changes),
            id,
            data.tick,
            idempotency_key,
        )

    @api.post("/runs/{id}/{action}", status_code=202)
    def transition(id: str, action: Literal["pause", "resume", "start", "cancel"]):
        return db.action(id, action)

    @api.post("/comparisons")
    def comparison(pair: Pair):
        return compare(db, pair.control, pair.treatment)

    @api.get("/artifacts/{id}")
    def export(id: str):
        return JSONResponse(
            db.export(id),
            headers={"Content-Disposition": f'attachment; filename="garden-{id}.json"'},
        )

    @api.delete("/runs/{id}")
    def delete(id: str, confirm: str):
        if confirm != id:
            raise Conflict("Confirm run ID")
        db.delete(id)
        return {"deleted": id}

    app.include_router(api)
    bundled = Path(__file__).with_name("studio")
    dist = Path(
        os.getenv(
            "GARDEN_UI",
            bundled
            if bundled.is_dir()
            else Path(__file__).resolve().parents[1] / "frontend/dist",
        )
    )
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True))
    return app
