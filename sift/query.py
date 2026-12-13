"""Parse what someone typed into clauses.

    exception     a word. Optional, and may fall back to a prefix or a near spelling
    except*       every word starting with "except"
    read_text     written as one word, so treated as a phrase, but optional
    "with open"   a phrase. Every result must contain it, exactly
"""

import re
from dataclasses import dataclass
from typing import Literal

from sift.tokenizer import normalise, words

PART = re.compile(r'"([^"]*)"|([^ \t\r\n"]+)')
MAX_CLAUSES = 32


@dataclass(frozen=True)
class Clause:
    kind: Literal["word", "prefix", "phrase"]
    words: tuple[str, ...]
    required: bool = False


def parse(query: str) -> list[Clause]:
    clauses = []
    for match in PART.finditer(normalise(query)):
        quoted, bare = match.groups()
        found = tuple(words(bare if quoted is None else quoted))
        if not found:
            continue
        if quoted is not None:
            clauses.append(Clause("phrase", found, required=True))
        elif len(found) > 1:
            clauses.append(Clause("phrase", found))
        elif bare.endswith("*"):
            clauses.append(Clause("prefix", found))
        else:
            clauses.append(Clause("word", found))
    return list(dict.fromkeys(clauses))[:MAX_CLAUSES]  # repeating a word adds nothing
