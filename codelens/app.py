"""Single-user local app. Bind to loopback only."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sqlite3
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .diff import ReviewError, LIMIT
from .integrations import MODEL
from .review import review, markdown

STATIC = Path(__file__).parent / "static"
DB = Path(os.getenv("CODELENS_DB", Path(__file__).resolve().parents[1] / "data" / "reviews.sqlite3"))
app = FastAPI(title="CodeLens", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
app.mount("/assets", StaticFiles(directory=STATIC), name="assets")


@app.middleware("http")
async def local_only(request: Request, call_next):
    origin = request.headers.get("origin")
    if origin and origin != "http://" + request.headers["host"]:
        return JSONResponse({"detail": "Use the local CodeLens window."}, status_code=403)
    if request.method not in ("GET", "HEAD") and request.headers.get("x-codelens") != "local":
        return JSONResponse({"detail": "Missing local client header."}, status_code=403)
    content_length = request.headers.get("content-length", "0")
    if not content_length.isdigit() or len(content_length) > 8 or int(content_length) > 1500000:
        return JSONResponse({"detail": "Request too large."}, status_code=413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'")
    return response


@contextmanager
def database():
    DB.parent.mkdir(exist_ok=True, parents=True)
    db = sqlite3.connect(DB, timeout=8)
    try:
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS reviews (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
            yield db
    finally:
        db.close()


def load(db, rid):
    row = db.execute("SELECT payload FROM reviews WHERE id=?", (rid,)).fetchone()
    if not row:
        raise HTTPException(404, "Review not found.")
    return json.loads(row[0])


class Input(BaseModel):
    kind: Literal["github", "diff", "sample"]
    value: str = Field("", max_length=LIMIT)
    title: str = Field("", max_length=100)
    ai: bool = False


class Change(BaseModel):
    status: Literal["open", "reviewed", "dismissed"]


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/config")
def config():
    return {"model": MODEL, "token": bool(os.getenv("CODELENS_GITHUB_TOKEN"))}


@app.get("/api/reviews")
def history():
    with database() as db:
        summaries = []
        for (payload,) in db.execute("SELECT payload FROM reviews ORDER BY rowid DESC"):
            data = json.loads(payload)
            summary = {k: data[k] for k in ("id", "created", "repo", "title", "kind", "model", "number") if k in data}
            summary["fileCount"] = len(data["files"])
            summary["findings"] = [{k: f[k] for k in ("severity", "category", "status", "source")} for f in data["findings"]]
            summaries.append(summary)
        return summaries


@app.post("/api/reviews")
def create(body: Input):
    try:
        data = review(**body.model_dump())
    except ReviewError as e:
        raise HTTPException(400, str(e)) from e
    with database() as db:
        db.execute("INSERT INTO reviews VALUES (?, ?)", (data["id"], json.dumps(data)))
        db.execute("DELETE FROM reviews WHERE rowid NOT IN (SELECT rowid FROM reviews ORDER BY rowid DESC LIMIT 50)")
    return data


@app.get("/api/reviews/{rid}")
def detail(rid: str):
    with database() as db:
        return load(db, rid)


@app.patch("/api/reviews/{rid}/findings/{fid}")
def classify(rid: str, fid: int, body: Change):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        data = load(db, rid)
        if not 0 <= fid < len(data["findings"]):
            raise HTTPException(404, "Finding not found.")
        data["findings"][fid]["status"] = body.status
        db.execute("UPDATE reviews SET payload=? WHERE id=?", (json.dumps(data), rid))
        return data


@app.delete("/api/reviews/{rid}")
def delete(rid: str):
    with database() as db:
        db.execute("DELETE FROM reviews WHERE id=?", (rid,))
    return {"removed": rid}


@app.get("/api/reviews/{rid}/report")
def export(rid: str):
    with database() as db:
        data = load(db, rid)
    return PlainTextResponse(markdown(data), headers={"Content-Disposition": f'attachment; filename="CodeLens-{data["id"][:8]}.md"'})
