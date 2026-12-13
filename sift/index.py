"""The positional inverted index: for each word, where it appears.

    term -> [(document, (title positions, page positions, body positions)), ...]

Postings stay encoded in memory and are decoded only for the words in a query.
"""

from bisect import bisect_left
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import asdict, dataclass

from sift.codec import Reader, write_deltas, write_varint
from sift.tokenizer import normalise, words

FIELDS = ("title", "page", "body")

Positions = tuple[tuple[int, ...], ...]  # one tuple of positions per field


@dataclass(frozen=True)
class Document:
    url: str
    title: str
    page: str
    body: str

    @classmethod
    def create(cls, url: str, title: str, page: str, body: str) -> "Document":
        return cls(url, normalise(title), normalise(page), normalise(body))

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


class Index:
    def __init__(
        self,
        documents: list[Document],
        lengths: list[tuple[int, ...]],
        terms: list[str],
        frequencies: list[int],
        offsets: list[int],
        postings: bytes,
    ) -> None:
        self.documents = documents
        self.lengths = lengths  # words in each field of each document
        self.terms = terms  # sorted
        self.frequencies = frequencies  # documents containing each term
        self.offsets = offsets  # where each term's postings start
        self.postings = postings

        count = max(len(documents), 1)
        self.average_lengths = tuple(
            sum(length[field] for length in lengths) / count for field in range(len(FIELDS))
        )

    def find(self, term: str) -> int | None:
        """The term's number, or None if no document contains it."""
        place = bisect_left(self.terms, term)
        found = place < len(self.terms) and self.terms[place] == term
        return place if found else None

    def with_prefix(self, prefix: str) -> list[int]:
        """Terms are sorted, so everything sharing a prefix sits together."""
        matches = []
        for number in range(bisect_left(self.terms, prefix), len(self.terms)):
            if not self.terms[number].startswith(prefix):
                break
            matches.append(number)
        return matches

    def read(self, term_number: int) -> dict[int, Positions]:
        reader = Reader(self.postings, self.offsets[term_number])
        found = {}
        document = 0
        for _ in range(self.frequencies[term_number]):
            document += reader.varint()
            found[document] = tuple(reader.deltas() for _ in FIELDS)
        return found


def build(documents: Iterable[Document]) -> Index:
    documents = list(documents)
    lengths = []
    gathered: dict[str, dict[int, list[list[int]]]] = defaultdict(dict)

    for number, document in enumerate(documents):
        field_words = [words(getattr(document, field)) for field in FIELDS]
        lengths.append(tuple(len(found) for found in field_words))
        for field, found in enumerate(field_words):
            for position, word in enumerate(found):
                places = gathered[word].setdefault(number, [[] for _ in FIELDS])
                places[field].append(position)

    terms = sorted(gathered)
    frequencies, offsets = [], []
    postings = bytearray()
    for term in terms:
        frequencies.append(len(gathered[term]))
        offsets.append(len(postings))
        previous = 0
        for number, places in gathered[term].items():  # already in document order
            write_varint(postings, number - previous)
            previous = number
            for positions in places:
                write_deltas(postings, positions)

    return Index(documents, lengths, terms, frequencies, offsets, bytes(postings))
