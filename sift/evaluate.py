"""Score the ranking against a small set of queries with known good answers."""

import json
from dataclasses import dataclass
from pathlib import Path

from sift.engine import Engine

DEPTH = 10


@dataclass(frozen=True)
class Report:
    queries: int
    first: int  # queries with a right answer at the top
    top_three: int
    top_ten: int
    reciprocal_rank: float  # mean of 1/rank of the first right answer
    ranks: list[tuple[str, int | None]]


def evaluate(engine: Engine, path: Path) -> Report:
    cases = json.loads(path.read_text(encoding="utf-8"))
    known = {document.url for document in engine.index.documents}
    ranks = []
    for case in cases:
        relevant = {url for url in known if url.endswith(tuple(case["relevant"]))}
        if len(relevant) != len(case["relevant"]):
            raise ValueError(f"expected answers missing from the index: {case['query']}")
        hits = engine.search(case["query"], limit=DEPTH).hits
        urls = [engine.index.documents[hit.document].url for hit in hits]
        rank = next((place for place, url in enumerate(urls, 1) if url in relevant), None)
        ranks.append((case["query"], rank))

    def within(depth: int) -> int:
        return sum(rank is not None and rank <= depth for _, rank in ranks)

    mean = sum(1 / rank for _, rank in ranks if rank) / len(ranks)
    return Report(len(ranks), within(1), within(3), within(DEPTH), mean, ranks)
