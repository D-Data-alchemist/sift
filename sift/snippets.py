"""Pick the part of a document that best shows why it matched.

Results are lists of segments, not HTML, so whoever displays them can't
accidentally run markup that was inside a document.
"""

from dataclasses import dataclass

from sift.tokenizer import Token, tokenize

WINDOW = 32  # words
LEAD = 5  # words of context before the first match


@dataclass(frozen=True)
class Segment:
    text: str
    hit: bool


def highlight(text: str, sought: list[tuple[str, ...]]) -> list[Segment]:
    """The whole text, split into matching and other parts."""
    tokens = tokenize(text)
    return _segments(text, tokens, _labels(tokens, sought), 0, len(text))


def snippet(text: str, sought: list[tuple[str, ...]]) -> list[Segment]:
    tokens = tokenize(text)
    if not tokens:
        return []
    labels = _labels(tokens, sought)

    # Prefer the window showing the most different matches, then the most
    # matches, then the earliest.
    best, best_value = 0, (0, 0)
    for place in sorted(labels):
        start = max(0, min(place - LEAD, len(tokens) - WINDOW))
        inside = [labels[i] for i in range(start, start + WINDOW) if i in labels]
        value = (len(set(inside)), len(inside))
        if value > best_value:
            best, best_value = start, value

    last = min(best + WINDOW, len(tokens)) - 1
    start = 0 if best == 0 else tokens[best].start
    end = len(text) if last == len(tokens) - 1 else tokens[last].end
    segments = _segments(text, tokens, labels, start, end)
    if start > 0:
        segments.insert(0, Segment("… ", False))
    if end < len(text):
        segments.append(Segment(" …", False))
    return segments


def _labels(tokens: list[Token], sought: list[tuple[str, ...]]) -> dict[int, int]:
    """Which tokens match, and which of the sought phrases each belongs to."""
    labels: dict[int, int] = {}
    for label, phrase in enumerate(sought):
        for start in range(len(tokens) - len(phrase) + 1):
            if all(tokens[start + i].text == word for i, word in enumerate(phrase)):
                for i in range(len(phrase)):
                    labels.setdefault(start + i, label)
    return labels


def _segments(
    text: str, tokens: list[Token], labels: dict[int, int], start: int, end: int
) -> list[Segment]:
    segments = []
    cursor = start
    for place in sorted(labels):
        token = tokens[place]
        if token.start < start or token.end > end:
            continue
        if token.start > cursor:
            segments.append(Segment(text[cursor : token.start], False))
        segments.append(Segment(text[token.start : token.end], True))
        cursor = token.end
    if cursor < end:
        segments.append(Segment(text[cursor:end], False))
    return segments
