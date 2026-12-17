"""Web API and frontend.  uvicorn src.api:app_factory --factory"""

import os
import time

from fastapi import Body, FastAPI, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import add_content
from .engine import SearchEngine
from .setup_data import INDEX, ROOT, SAMPLE, build

MAX_BYTES = 1_000_000


def create_app(engine, allow_add=True):
    app = FastAPI(title="Advanced Search Engine")
    app.add_middleware(CORSMiddleware, allow_origins=["*"],
                       allow_methods=["*"], allow_headers=["*"])

    @app.get("/api/health")
    def health():
        return {"status": "ok", "documents": engine.keyword.num_docs,
                "semantic": engine.semantic is not None}

    @app.get("/api/search")
    def search(q: str = Query(..., max_length=300), mode: str = "keyword",
               page: int = Query(1, ge=1, le=1000),
               page_size: int = Query(10, ge=1, le=50)):
        start = time.perf_counter()
        try:
            total, results = engine.search_page(
                q, mode, page_size, (page - 1) * page_size)
        except ValueError as error:
            raise HTTPException(400, str(error))
        took = round((time.perf_counter() - start) * 1000, 2)
        return {"total": total, "took_ms": took, "results": results}

    @app.get("/api/suggest")
    def suggest(q: str = Query("", max_length=300)):
        return {"suggestions": engine.suggest(q)}

    @app.get("/api/documents/{doc_id}")
    def document(doc_id: int):
        found = engine.get_document(doc_id)
        if found is None:
            raise HTTPException(404, "document not found")
        return found

    def add(parse):
        if not allow_add:
            raise HTTPException(403, "adding content is disabled")
        try:
            return add_content.add_documents(engine, parse())
        except (ValueError, TypeError, AttributeError) as error:
            raise HTTPException(400, str(error))

    async def read_text(request):
        data = bytearray()
        async for chunk in request.stream():
            data += chunk
            if len(data) > MAX_BYTES:
                raise HTTPException(413, "input too large")
        return data.decode("utf-8", errors="replace")

    @app.post("/add/json")
    async def add_json(request: Request):
        text = await read_text(request)
        return await run_in_threadpool(add, lambda: add_content.parse_json(text))

    @app.post("/add/text")
    async def add_text(request: Request):
        text = await read_text(request)
        return await run_in_threadpool(add, lambda: add_content.parse_text(text))

    @app.post("/add/manual")
    def add_manual(data: dict = Body(...)):
        return add(lambda: add_content.parse_manual(
            data.get("title"), data.get("body"), data.get("tags")))

    # Last, so the API routes win.
    app.mount("/", StaticFiles(directory=os.path.join(ROOT, "frontend"),
                               html=True), name="frontend")
    return app


def app_factory():
    def path(name):
        return os.path.join(INDEX, name)

    if not os.path.exists(path("doc_info.json")):
        build(SAMPLE, INDEX)

    engine = SearchEngine(
        path("lexicon.txt"), path("barrels"), path("forward_index.txt"),
        path("doc_info.json"), path("questions.jsonl"), path("semantic"),
        log_path=path("query_log.txt"), delta_dir=path("delta"))
    return create_app(engine, allow_add=os.environ.get("ENABLE_ADD") == "1")
