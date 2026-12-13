"""Match documents to a query and rank them with BM25F.

For each query word in each document:

    frequency = sum over fields of  weight * count / (1 - b + b * length / average)
    score     = idf * frequency * (k1 + 1) / (frequency + k1)

The fields are combined before the curve that flattens repeated words, not
after. Otherwise a word in both title and body would escape the flattening.

demo/src/engine/engine.ts is a port of this file. Change both together.
"""

import math
from dataclasses import dataclass

from sift.fuzzy import allowed_typos, distance, letter_mask, may_be_near
from sift.index import FIELDS, Index, Positions
from sift.query import Clause, parse
from sift.snippets import Segment, highlight, snippet

K1 = 1.2
WEIGHTS = (3.0, 1.0, 1.0)  # title, page, body
B = (0.3, 0.3, 0.75)  # how much a long field counts against a document

PREFIX_BOOST = 0.8
TYPO_BOOST = 0.6  # once per typo
MAX_EXPANSIONS = 20
MIN_PREFIX = 3


@dataclass(frozen=True)
class Contribution:
    """What one part of the query added to one document's score."""

    clause: str
    matched: tuple[str, ...]  # the words found, which may differ from those typed
    how: str  # exact, phrase, prefix or typo
    document_frequency: int
    idf: float
    counts: tuple[int, ...]  # per field
    boost: float
    score: float


@dataclass(frozen=True)
class Hit:
    document: int
    score: float
    why: list[Contribution]
    title: list[Segment]
    snippet: list[Segment]


@dataclass(frozen=True)
class Results:
    total: int
    hits: list[Hit]


@dataclass(frozen=True)
class Candidate:
    """One way a clause can match: its words, and the documents they are in."""

    matched: tuple[str, ...]
    how: str
    boost: float
    postings: dict[int, Positions]


class Engine:
    def __init__(self, index: Index) -> None:
        self.index = index
        self.masks = [letter_mask(term) for term in index.terms]

    def search(self, query: str, limit: int = 10, offset: int = 0) -> Results:
        clauses = parse(query)
        matches = [self._match(clause) for clause in clauses]

        found: set[int] = set().union(*matches)
        for clause, match in zip(clauses, matches, strict=True):
            if clause.required:
                found &= match.keys()

        ranked = []
        for document in found:
            why = [match[document] for match in matches if document in match]
            ranked.append((sum(part.score for part in why), document, why))
        ranked.sort(key=lambda row: (-row[0], row[1]))

        hits = []
        for score, document, why in ranked[offset : offset + limit]:
            text = self.index.documents[document]
            sought = [part.matched for part in why]
            hits.append(
                Hit(document, score, why, highlight(text.title, sought), snippet(text.body, sought))
            )
        return Results(len(ranked), hits)

    def _match(self, clause: Clause) -> dict[int, Contribution]:
        """The best-scoring way each document satisfies the clause.

        Best, not total: a document shouldn't win for holding many near spellings.
        """
        best: dict[int, Contribution] = {}
        for candidate in self._candidates(clause):
            for document, part in self._score(clause, candidate).items():
                if document not in best or part.score > best[document].score:
                    best[document] = part
        return best

    def _candidates(self, clause: Clause) -> list[Candidate]:
        if clause.kind == "phrase":
            postings = self._phrase(clause.words)
            return [Candidate(clause.words, "phrase", 1.0, postings)] if postings else []

        word = clause.words[0]
        number = self.index.find(word)
        if clause.kind == "word" and number is not None:
            return [Candidate((word,), "exact", 1.0, self.index.read(number))]

        if clause.kind == "prefix" or len(word) >= MIN_PREFIX:
            numbers = self._commonest([(0, n) for n in self.index.with_prefix(word)])
            if numbers or clause.kind == "prefix":
                return [self._single(n, "prefix", PREFIX_BOOST) for _, n in numbers]

        near = self._commonest(self._near(word))
        return [self._single(n, "typo", TYPO_BOOST**typos) for typos, n in near]

    def _near(self, word: str) -> list[tuple[int, int]]:
        """Every indexed word within a few typos, with how many it takes."""
        limit = allowed_typos(word)
        mask = letter_mask(word)
        near = []
        for number, term in enumerate(self.index.terms):
            if may_be_near(mask, self.masks[number], limit):
                typos = distance(word, term, limit)
                if typos is not None:
                    near.append((typos, number))
        return near

    def _commonest(self, numbers: list[tuple[int, int]]) -> list[tuple[int, int]]:
        """Fewest typos first, then words in the most documents."""
        frequency = self.index.frequencies
        return sorted(numbers, key=lambda n: (n[0], -frequency[n[1]], n[1]))[:MAX_EXPANSIONS]

    def _single(self, number: int, how: str, boost: float) -> Candidate:
        return Candidate((self.index.terms[number],), how, boost, self.index.read(number))

    def _phrase(self, phrase: tuple[str, ...]) -> dict[int, Positions]:
        """Documents with the words side by side in one field, and where they start."""
        numbers = [self.index.find(word) for word in phrase]
        if None in numbers:
            return {}
        first, *rest = [self.index.read(number) for number in numbers]
        found = {}
        for document, fields in first.items():
            if not all(document in postings for postings in rest):
                continue
            starts = tuple(
                tuple(
                    start
                    for start in positions
                    if all(
                        start + step in postings[document][field]
                        for step, postings in enumerate(rest, start=1)
                    )
                )
                for field, positions in enumerate(fields)
            )
            if any(starts):
                found[document] = starts
        return found

    def _score(self, clause: Clause, candidate: Candidate) -> dict[int, Contribution]:
        frequency = len(candidate.postings)
        total = len(self.index.documents)
        idf = math.log(1 + (total - frequency + 0.5) / (frequency + 0.5))

        scored = {}
        for document, positions in candidate.postings.items():
            counts = tuple(len(places) for places in positions)
            score = candidate.boost * idf * self._saturated(document, counts)
            scored[document] = Contribution(
                " ".join(clause.words), candidate.matched, candidate.how,
                frequency, idf, counts, candidate.boost, score,
            )  # fmt: skip
        return scored

    def _saturated(self, document: int, counts: tuple[int, ...]) -> float:
        weighted = 0.0
        for field in range(len(FIELDS)):
            if counts[field]:
                relative = self.index.lengths[document][field] / self.index.average_lengths[field]
                weighted += WEIGHTS[field] * counts[field] / (1 - B[field] + B[field] * relative)
        return weighted * (K1 + 1) / (weighted + K1)
