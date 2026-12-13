"""Command line: build, search, eval and serve."""

import argparse
import json
import sys
import time
from pathlib import Path

from sift import storage
from sift.engine import Engine, Hit
from sift.evaluate import DEPTH, evaluate
from sift.index import FIELDS, Document, build

DEFAULT_INDEX = Path("data")


def read_corpus(path: Path) -> list[Document]:
    """One JSON object per line, with url, title, page and body."""
    with path.open(encoding="utf-8") as file:
        return [Document.create(**json.loads(line)) for line in file if line.strip()]


def run_build(args: argparse.Namespace) -> None:
    started = time.perf_counter()
    index = build(read_corpus(args.corpus))
    storage.save(index, args.index)
    size = (args.index / "index.sift").stat().st_size
    print(
        f"{len(index.documents)} documents, {len(index.terms)} terms, "
        f"{size:,} bytes, {time.perf_counter() - started:.2f}s"
    )


def run_search(args: argparse.Namespace) -> None:
    engine = Engine(storage.load(args.index))
    started = time.perf_counter()
    results = engine.search(args.query, args.limit)
    print(f"{results.total} results in {(time.perf_counter() - started) * 1000:.1f} ms\n")
    for place, hit in enumerate(results.hits, start=1):
        document = engine.index.documents[hit.document]
        print(f"{place}. {document.title}  ({hit.score:.3f})\n   {document.url}")
        print("   " + "".join(f"[{s.text}]" if s.hit else s.text for s in hit.snippet))
        if args.explain:
            explain(hit)
        print()


def explain(hit: Hit) -> None:
    for part in hit.why:
        counts = ", ".join(
            f"{field} {count}" for field, count in zip(FIELDS, part.counts, strict=True) if count
        )
        print(
            f"     {part.score:7.3f}  {part.clause} -> {' '.join(part.matched)} ({part.how}); "
            f"{counts}; idf {part.idf:.3f}; boost {part.boost:.2f}"
        )


def run_eval(args: argparse.Namespace) -> None:
    report = evaluate(Engine(storage.load(args.index)), args.queries)
    for query, rank in report.ranks:
        print(f"{rank or f'>{DEPTH}':>4}  {query}")
    print(
        f"\n{report.queries} queries. Right answer first: {report.first}. "
        f"In the top 3: {report.top_three}. In the top {DEPTH}: {report.top_ten}. "
        f"Mean reciprocal rank: {report.reciprocal_rank:.3f}"
    )


def run_serve(args: argparse.Namespace) -> None:
    import uvicorn

    from sift.api import create_app

    uvicorn.run(create_app(Engine(storage.load(args.index))), host="127.0.0.1", port=args.port)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to something narrower
    parser = argparse.ArgumentParser(prog="sift", description="A small search engine.")
    parser.add_argument("--index", type=Path, default=DEFAULT_INDEX, help="index folder")
    commands = parser.add_subparsers(required=True)

    command = commands.add_parser("build", help="build an index from a JSONL corpus")
    command.add_argument("corpus", type=Path)
    command.set_defaults(run=run_build)

    command = commands.add_parser("search", help="search the index")
    command.add_argument("query")
    command.add_argument("--limit", type=int, default=5)
    command.add_argument("--explain", action="store_true", help="show where each score came from")
    command.set_defaults(run=run_search)

    command = commands.add_parser("eval", help="score the ranking on known queries")
    command.add_argument("queries", type=Path)
    command.set_defaults(run=run_eval)

    command = commands.add_parser("serve", help="run the HTTP API")
    command.add_argument("--port", type=int, default=8000)
    command.set_defaults(run=run_serve)

    args = parser.parse_args()
    try:
        args.run(args)
    except (FileNotFoundError, storage.IndexFormatError) as error:
        sys.exit(f"sift: {error}")
