from pathlib import Path

import pytest

from sift.cli import read_corpus
from sift.engine import Engine
from sift.index import Document, build

ROOT = Path(__file__).parents[1]


def engine_for(*bodies: str) -> Engine:
    """A tiny index with untitled documents, for checking one thing at a time."""
    return Engine(build(Document.create("", "", "", body) for body in bodies))


def found(engine: Engine, query: str) -> list[int]:
    return [hit.document for hit in engine.search(query, limit=1000).hits]


@pytest.fixture(scope="session")
def docs_engine() -> Engine:
    return Engine(build(read_corpus(ROOT / "corpus" / "python-docs.jsonl")))
