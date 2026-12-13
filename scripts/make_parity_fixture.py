"""Record what Python answers for many queries, so the browser port can be compared.

    python scripts/make_parity_fixture.py

Reads demo/public/data and writes demo/test/parity.json.
"""

import json
import random
from dataclasses import asdict
from pathlib import Path

from sift import storage
from sift.engine import Engine

ROOT = Path(__file__).parents[1]
BY_HAND = [
    '"with open"', '"with open" file', "read_text", "os.path.join", "exc*", "a*", '"for" loop',
    "excepton", "lsit", "don't", "THE the The", '"unclosed phrase', "zzzzzz", '"zzzzzz" list',
    "  ", "!?", "café", "naïve", "“smart quotes”", "0x1F", "__init__", "*", "list*ing", "İstanbul",
]  # fmt: skip


def made_up(engine: Engine, count: int) -> list[str]:
    """Random words, phrases, prefixes and misspellings taken from the index."""
    rng = random.Random(7)
    queries = []
    for _ in range(count):
        parts = []
        for _ in range(rng.randint(1, 4)):
            word = rng.choice(engine.index.terms)
            body = rng.choice(engine.index.documents).body.split()
            place = rng.randrange(len(body))
            cut = rng.randrange(len(word))
            parts.append(
                rng.choice([
                    word,
                    word[:cut] + word[cut + 1 :],
                    word[: cut + 1] + "*",
                    body[place].replace('"', ""),
                    '"' + " ".join(body[place : place + 2]).replace('"', "") + '"',
                ])
            )  # fmt: skip
        queries.append(" ".join(parts))
    return queries


def main() -> None:
    engine = Engine(storage.load(ROOT / "demo" / "public" / "data"))
    cases = json.loads((ROOT / "eval" / "relevance.json").read_text(encoding="utf-8"))
    queries = [case["query"] for case in cases] + BY_HAND + made_up(engine, 200)
    answers = [{"query": q, **asdict(engine.search(q, limit=10))} for q in queries]
    target = ROOT / "demo" / "test" / "parity.json"
    target.write_text(json.dumps(answers, ensure_ascii=False), encoding="utf-8")
    print(f"{len(answers)} queries written to {target.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
