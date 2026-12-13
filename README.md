# sift

sift is a small search engine. It finds words, phrases, word beginnings and near
spellings, puts the best match first, and shows how each score was made. I wrote the
index and the ranking myself, without a search library, to learn how they work.

![sift searching the Python documentation and explaining its top result](portfolio/screenshot.png)

It searches 723 sections of the official Python documentation. The text's source and
licence are in [corpus/NOTICE.md](corpus/NOTICE.md).

## Run it

I ran these on Windows with Python 3.14 and have not tried older versions. On Windows the
first two lines are `python -m venv .venv` and `.venv\Scripts\activate`.

```sh
python3 -m venv .venv            # macOS and Linux form, not run by me
source .venv/bin/activate        # macOS and Linux form, not run by me
pip install -e ".[dev]"

sift build corpus/python-docs.jsonl
sift search "generater expresions" --explain
sift eval eval/relevance.json
sift serve --port 8000           # then open http://127.0.0.1:8000/docs
```

What you can type:

| Query | Meaning |
|---|---|
| `sort list` | Sections with either word. Having both scores higher. |
| `"with open"` | These words, side by side. Results must contain them. |
| `immut*` | Words that start with "immut". |
| `read_text` | Treated as the phrase "read text", but not required. |

The browser demo needs Node 24:

```sh
sift --index demo/public/data build corpus/python-docs.jsonl
python scripts/make_parity_fixture.py
cd demo
npm install
npm test
npm run build
npm run preview                  # http://localhost:4141 (I checked dist/ with my own static server instead)
```

## How the code works

There are two jobs: build the index once, then answer many searches from it.

### Building

1. `sift build` starts in [sift/cli.py](sift/cli.py). `read_corpus` reads one document
   per line. Each has a URL, a title, the title of its page, and a body.
2. `build` in [sift/index.py](sift/index.py) splits each field into lowercase words with
   [sift/tokenizer.py](sift/tokenizer.py).
3. For each word it records which documents contain it, and at which positions in each
   field. This is an inverted index. It works like the index at the back of a book.
4. `save` in [sift/storage.py](sift/storage.py) writes two files: `index.sift`, the index,
   and `docs.json`, the original text used for snippets.

### One search, step by step

Take `generater expresions`, with both words misspelled.

1. `parse` in [sift/query.py](sift/query.py) turns the text into two clauses of kind `word`.
2. `Engine.search` in [sift/engine.py](sift/engine.py) asks `_candidates` how each clause
   can match. It looks for the exact word, then words that begin with it, then near spellings.
3. Neither word is in the index and nothing begins with them. So `_near` uses
   [sift/fuzzy.py](sift/fuzzy.py) and finds "generator" and "expressions", one typo away.
4. The index gives the documents and positions for each of those words. `_score` gives
   each document points for them. A near spelling earns 60% of the normal points.
5. `search` adds the points for each document and sorts. Equal scores keep document order.
6. For the results being shown, [sift/snippets.py](sift/snippets.py) picks the 32 words
   that show the most different matches.
7. Every result carries its list of `Contribution`s. That is what `--explain`, the API's
   `why` field and "Why this result?" in the demo all show.

### Folders

```
sift/       the engine, command line and API
tests/      Python tests
corpus/     the text being searched, its licence and what I changed
eval/       42 queries with the sections I expect them to find
scripts/    make the corpus, and record Python's answers for the browser test
demo/       the browser version. demo/src/engine is a port of the Python search
portfolio/  screenshot and write-up
```

### The hard parts

**Ranking.** This is BM25F, from `_saturated` in [sift/engine.py](sift/engine.py):

```python
relative = self.index.lengths[document][field] / self.index.average_lengths[field]
weighted += WEIGHTS[field] * counts[field] / (1 - B[field] + B[field] * relative)
```

then

```python
return weighted * (K1 + 1) / (weighted + K1)
```

The first part adds up how often the word appears. A title match counts three times as
much as one in the body, and a match in a long field counts for less. The second part
flattens the result. Ten mentions are better than one, but not ten times better. The
caller multiplies this by `idf`, which is larger for rarer words. That is why
"generator" matters more than "a".

**Storing numbers in few bytes.** This is from [sift/codec.py](sift/codec.py):

```python
while value > 0x7F:
    out.append((value & 0x7F) | 0x80)
    value >>= 7
out.append(value)
```

Each byte holds seven bits of the number. The eighth bit says whether more bytes follow.
Numbers up to 127 take one byte. Positions always go up, so I store the gap from the last
one instead of the position itself, and gaps are usually small. The 495,206 numbers in
the postings take 544,756 bytes. At four bytes each they would take 1,980,824.

**Skipping words that can't be a near spelling.** This is from [sift/fuzzy.py](sift/fuzzy.py):

```python
return (mask ^ other).bit_count() <= 2 * limit
```

Measuring the typos between two words is slow, and there are 8,555 words to check. So
each word gets a mask with one bit for each letter it uses. One typo can add a letter,
remove one, or swap one for another. That changes at most two bits. If more bits differ,
the words are too far apart and I skip the slow step.

## Why I chose these tools

| Tool | What it does here | Why I chose it | What I gave up | Alternative |
|---|---|---|---|---|
| Python | Builds the index and answers searches | Clear enough to read the ranking formula straight from the code | Speed. Checking every word for typos is slow in Python | Rust or Go |
| My own index file | Stores the index on disk | Learning how it works was the point, and the browser can read the same file | Adding a document means rebuilding it all | SQLite's FTS5, which I'd use in a real product |
| FastAPI | The HTTP API in `sift/api.py` | It checks the limits on each parameter and writes the API docs page | Extra packages for three routes | Python's `http.server` |
| TypeScript | The search in the browser | The demo needs no server, and types catch mistakes in the port | Two copies of the search logic to keep the same | Calling the Python API |
| Vite | Builds the demo | One small config file, and relative paths so it can sit in any folder | One more build tool | Plain `tsc` |
| pytest | Runs the Python tests | Plain `assert`, and fixtures to share a built index | Nothing I missed here | `unittest` |
| Hypothesis | Makes up documents and queries for the tests | It tries cases I wouldn't think of | Slower tests, and rules are harder to write than examples | Only hand-written cases |
| Node's test runner | Compares the port with Python | It comes with Node and runs TypeScript directly | Fewer features than a full test tool | Vitest |

## Mistakes I made

The full notes are in [BUILD_LOG.md](BUILD_LOG.md).

1. **One typo made a search 25 times slower.** A misspelled search took about 800 ms, and
   the correct spelling took 30 ms. Every unknown word was measured against thousands of
   others. The letter mask above brought it down to about 116 ms.
2. **I assumed the browser didn't need that fix.** I left the mask out of the TypeScript
   version and wrote that it was fast enough, without measuring. In a real browser the
   search blocked the page for 100 to 190 ms. With the mask, later runs took 23 to 30 ms.

These were measured on a busy 4-core i5-6200U laptop, so they are rough.

## Tests

```sh
pytest                # 41 tests
cd demo && npm test   # 3 tests, one of which compares 266 queries with Python
```

- BM25F scores are checked against numbers I worked out by hand. The sums are in
  [tests/test_ranking.py](tests/test_ranking.py).
- Random documents check that the index survives saving, that every result really
  contains what it claims, and that no phrase is missed.
- Damaged, mismatched and wrong-version index files are refused.
- The browser port must match Python on order, scores, snippets and explanations.

**How good is the ranking?** `sift eval` runs 42 queries. The right section came first for
35, in the top three for 39, and in the top ten for all 42. The mean reciprocal rank is
0.886. I wrote the queries after reading the section titles, so this flatters the
engine. I set the weights before the first run and haven't changed them since.

**Not tested:** large collections, many users at once, languages that don't put spaces
between words, and any browser except Chrome.

## Limits and what's next

- "exception" and "exceptions" are different words here. Joining them comes first.
- A real word typed by mistake, like "form" for "from", is not corrected.
- Finding near spellings checks the whole word list, so it slows down as the list grows.
- The index is built in memory and can't be updated in place.
- I'd like someone else to write the test queries. That would be a fairer score.

## Licence

My code is under the [MIT licence](LICENSE). The documentation text is under the
[Python licence](corpus/PYTHON-LICENSE.txt). This project is not affiliated with the
Python Software Foundation.
