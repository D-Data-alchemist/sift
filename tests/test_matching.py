from conftest import engine_for, found

from sift.fuzzy import distance


def test_quoted_phrase_needs_the_words_together_and_in_order():
    engine = engine_for("with open files", "open with files", "with files open")
    assert found(engine, '"with open"') == [0]


def test_phrase_does_not_run_across_fields():
    from sift.engine import Engine
    from sift.index import Document, build

    engine = Engine(build([Document.create("", "with", "", "open")]))
    assert found(engine, '"with open"') == []


def test_phrase_with_a_repeated_word():
    engine = engine_for("a b a c", "a b a b a c")
    assert found(engine, '"a b a b"') == [1]


def test_every_quoted_phrase_is_required_but_words_are_optional():
    engine = engine_for("red car", "red bus", "car")
    assert found(engine, '"red" car') == [0, 1]
    assert found(engine, '"red" "bus"') == [1]
    assert set(found(engine, "red car")) == {0, 1, 2}


def test_quoted_word_is_never_corrected():
    assert found(engine_for("exception"), '"excepton"') == []


def test_identifier_is_searched_as_a_phrase():
    assert found(engine_for("call read_text here", "text I read"), "read_text") == [0]


def test_prefix():
    engine = engine_for("exception", "except", "accept")
    assert set(found(engine, "exc*")) == {0, 1}


def test_unknown_word_tries_a_prefix_before_a_typo():
    (hit,) = engine_for("exception", "excel").search("excep").hits
    assert (hit.document, hit.why[0].how) == (0, "prefix")


def test_typo_is_corrected_and_costs_score():
    engine = engine_for("exception", "nothing")
    (right,) = engine.search("exception").hits
    (wrong,) = engine.search("exeption").hits
    assert wrong.why[0].how == "typo"
    assert wrong.why[0].matched == ("exception",)
    assert wrong.score < right.score


def test_known_word_is_not_corrected():
    assert found(engine_for("form", "from"), "form") == [0]


def test_short_words_are_not_corrected():
    assert found(engine_for("cat"), "cut") == []


def test_queries_with_nothing_to_find():
    engine = engine_for("cat")
    for query in ("", "   ", '""', "!?*", '"', "zzzzzz"):
        assert found(engine, query) == []


def test_unclosed_quote_is_ignored():
    assert found(engine_for("with open"), '"with open') == [0]


def test_accents_match_however_they_are_written():
    assert found(engine_for("café"), "café") == [0]


def test_paging():
    engine = engine_for(*["cat"] * 5)
    page = engine.search("cat", limit=2, offset=2)
    assert page.total == 5
    assert [hit.document for hit in page.hits] == [2, 3]


def test_distance():
    assert distance("list", "list", 1) == 0
    assert distance("lsit", "list", 1) == 1  # swapped neighbours count once
    assert distance("kitten", "sitting", 3) == 3
    assert distance("kitten", "sitting", 2) is None
