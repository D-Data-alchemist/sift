"""Check rules that must hold for any input, using made-up documents and queries."""

from pathlib import Path
from tempfile import TemporaryDirectory

from hypothesis import given, settings
from hypothesis import strategies as st

from sift import storage
from sift.codec import Reader, write_deltas, write_varint
from sift.engine import Engine
from sift.fuzzy import distance, letter_mask, may_be_near
from sift.index import FIELDS, Document, build
from sift.tokenizer import words

# Few words, so queries often hit and phrases often occur.
word = st.sampled_from(["cat", "cats", "catalog", "sat", "dog", "dogma", "château", "naïve", "read_text"])
text = st.lists(word, max_size=12).map(" ".join)
documents = st.lists(
    st.builds(Document.create, url=st.just("u"), title=text, page=text, body=text | st.text(max_size=30)),
    max_size=8,
)
query = st.lists(
    word | word.map(lambda w: w[:3] + "*") | st.lists(word, min_size=1, max_size=3).map(lambda p: f'"{" ".join(p)}"'),
    max_size=4,
).map(" ".join)  # fmt: skip


@given(st.lists(st.integers(0, 2**40)))
def test_numbers_survive_encoding(numbers):
    out = bytearray()
    for number in numbers:
        write_varint(out, number)
    write_deltas(out, sorted(numbers))
    reader = Reader(bytes(out))
    assert [reader.varint() for _ in numbers] == numbers
    assert list(reader.deltas()) == sorted(numbers)
    assert reader.position == len(out)


@settings(deadline=None)
@given(documents)
def test_index_survives_saving(docs):
    index = build(docs)
    with TemporaryDirectory() as folder:
        storage.save(index, Path(folder))
        loaded = storage.load(Path(folder))
    assert vars(loaded) == vars(index)


@given(documents)
def test_postings_give_back_the_original_words(docs):
    index = build(docs)
    rebuilt = [[{} for _ in FIELDS] for _ in docs]
    for number, term in enumerate(index.terms):
        for document, fields in index.read(number).items():
            for field, positions in enumerate(fields):
                for position in positions:
                    rebuilt[document][field][position] = term
    for document, fields in zip(docs, rebuilt, strict=True):
        for field, places in zip(FIELDS, fields, strict=True):
            assert [places[i] for i in range(len(places))] == words(getattr(document, field))


def holds(document: Document, phrase: tuple[str, ...]) -> bool:
    """The slow, obvious way to look for a phrase."""
    for field in FIELDS:
        have = words(getattr(document, field))
        if any(tuple(have[i : i + len(phrase)]) == phrase for i in range(len(have))):
            return True
    return False


@settings(deadline=None)
@given(documents, query)
def test_every_result_really_matches(docs, typed):
    quoted = [tuple(words(part)) for part in typed.split('"')[1::2]]
    results = Engine(build(docs)).search(typed, limit=100)
    assert results.total == len(results.hits)
    for hit in results.hits:
        assert hit.why
        for part in hit.why:
            assert holds(docs[hit.document], part.matched)
        for phrase in quoted:
            assert holds(docs[hit.document], phrase)


@settings(deadline=None)
@given(documents, st.lists(word, min_size=1, max_size=3).map(tuple))
def test_no_phrase_is_missed(docs, phrase):
    phrase = tuple(words(" ".join(phrase)))
    hits = Engine(build(docs)).search(f'"{" ".join(phrase)}"', limit=100).hits
    assert {hit.document for hit in hits} == {i for i, d in enumerate(docs) if holds(d, phrase)}


@settings(deadline=None)
@given(documents, query)
def test_snippets_only_contain_the_document(docs, typed):
    for hit in Engine(build(docs)).search(typed).hits:
        document = docs[hit.document]
        assert "".join(segment.text for segment in hit.title) == document.title
        shown = "".join(s.text for s in hit.snippet).removeprefix("… ").removesuffix(" …")
        assert shown in document.body


letters = st.text("abcd", max_size=7)


@given(letters, letters, st.integers(0, 3))
def test_shortcuts_never_change_the_distance(a, b, limit):
    true = full_distance(a, b)
    assert distance(a, b, limit) == (true if true <= limit else None)
    if true <= limit:
        assert may_be_near(letter_mask(a), letter_mask(b), limit)


def full_distance(a: str, b: str) -> int:
    """Edit distance straight from its definition, with no early exit."""
    if not a or not b:
        return len(a) + len(b)
    costs = {(i, 0): i for i in range(len(a) + 1)} | {(0, j): j for j in range(len(b) + 1)}
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            costs[i, j] = min(
                costs[i - 1, j] + 1,
                costs[i, j - 1] + 1,
                costs[i - 1, j - 1] + (a[i - 1] != b[j - 1]),
            )
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                costs[i, j] = min(costs[i, j], costs[i - 2, j - 2] + 1)
    return costs[len(a), len(b)]
