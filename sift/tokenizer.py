"""Turn text into lowercase word tokens, keeping where each one came from.

A token is a run of letters or digits. Everything else separates tokens, so
`read_text` gives "read", "text" in neighbouring positions. The query parser
relies on that: it treats `read_text` as a phrase.

demo/src/engine/tokenizer.ts must follow exactly the same rules.
"""

import re
import unicodedata
from typing import NamedTuple

WORD = re.compile(r"[^\W_]+")


class Token(NamedTuple):
    text: str
    start: int
    end: int


def normalise(text: str) -> str:
    """Compose accents, so the two ways of writing é become the same letter."""
    return unicodedata.normalize("NFC", text)


def tokenize(text: str) -> list[Token]:
    return [Token(m.group().lower(), m.start(), m.end()) for m in WORD.finditer(text)]


def words(text: str) -> list[str]:
    return [token.text for token in tokenize(text)]
