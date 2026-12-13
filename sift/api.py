"""HTTP API. Run it with `sift serve`."""

from dataclasses import asdict
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query

from sift.engine import Engine


def create_app(engine: Engine) -> FastAPI:
    app = FastAPI(title="sift", version="1.0.0")

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "documents": len(engine.index.documents)}

    @app.get("/search")
    def search(
        q: Annotated[str, Query(min_length=1, max_length=200)],
        limit: Annotated[int, Query(ge=1, le=50)] = 10,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> dict:
        results = engine.search(q, limit, offset)
        hits = []
        for hit in results.hits:
            document = engine.index.documents[hit.document]
            hits.append({**asdict(hit), "url": document.url, "page": document.page})
        return {"query": q, "total": results.total, "hits": hits}

    @app.get("/documents/{number}")
    def document(number: int) -> dict:
        if not 0 <= number < len(engine.index.documents):
            raise HTTPException(404, "No such document")
        return engine.index.documents[number].to_dict()

    return app
