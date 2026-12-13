"""BM25F against numbers worked out by hand, so the code isn't checking itself."""

import pytest
from conftest import ROOT, engine_for, found

from sift.engine import Engine
from sift.evaluate import evaluate
from sift.index import Document, build


def test_scores_match_hand_calculation():
    # Lengths 2, 4 and 3, so the average is 3. "cat" is in 2 of 3 documents.
    # idf = ln(1 + (3 - 2 + 0.5) / (2 + 0.5)) = ln 1.6 = 0.470004
    # doc 0: 1 / (0.25 + 0.75 * 2/3) = 1.333333, then * 2.2 / (1.333333 + 1.2) = 1.157895
    # doc 1: 2 / (0.25 + 0.75 * 4/3) = 1.6,      then * 2.2 / (1.6 + 1.2)      = 1.257143
    hits = engine_for("cat sat", "cat cat dog bird", "fish fish fish").search("cat").hits

    assert [hit.document for hit in hits] == [1, 0]
    assert hits[0].score == pytest.approx(0.590862, abs=1e-6)
    assert hits[1].score == pytest.approx(0.544215, abs=1e-6)


def test_fields_are_weighted_before_flattening():
    # Every field has its average length, so length changes nothing.
    # frequency = 3 * 1 (title) + 1 * 1 (body) = 4
    # 4 * 2.2 / (4 + 1.2) = 1.692308, and idf = ln(1 + 1.5 / 1.5) = ln 2 = 0.693147
    engine = Engine(
        build([
            Document.create("", "cat", "", "cat sat"),
            Document.create("", "dog", "", "fish bird"),
        ])
    )  # fmt: skip
    (hit,) = engine.search("cat").hits
    assert hit.score == pytest.approx(1.173018, abs=1e-6)


def test_contributions_add_up_to_the_score(docs_engine):
    for hit in docs_engine.search('"list comprehension" sort key excepton').hits:
        assert sum(part.score for part in hit.why) == hit.score


def test_equal_scores_keep_document_order():
    assert found(engine_for("cat", "cat", "cat"), "cat") == [0, 1, 2]


def test_repeating_a_query_word_changes_nothing():
    engine = engine_for("cat dog", "dog bird bird")
    assert engine.search("dog dog cat") == engine.search("dog cat")


def test_relevance_does_not_get_worse(docs_engine):
    report = evaluate(docs_engine, ROOT / "eval" / "relevance.json")
    assert report.queries == 42
    assert report.first >= 35
    assert report.top_ten == 42
