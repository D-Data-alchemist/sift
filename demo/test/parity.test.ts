// The browser port must give the same answers as Python, from the same index files.
// The expected answers come from scripts/make_parity_fixture.py.

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { Engine, type Hit, type Results } from "../src/engine/engine.ts";
import { Index } from "../src/engine/storage.ts";

type PythonHit = Omit<Hit, "why"> & {
  why: { clause: string; matched: string[]; how: string; document_frequency: number; counts: number[]; score: number }[];
};
type Expected = Omit<Results, "hits"> & { query: string; hits: PythonHit[] };

const read = (path: string) => readFileSync(new URL(path, import.meta.url));
const indexFile = read("../public/data/index.sift");
const docsFile = read("../public/data/docs.json");
const engine = new Engine(new Index(indexFile, docsFile));
const expected = JSON.parse(read("./parity.json").toString()) as Expected[];

test(`${expected.length} queries rank the same as in Python`, () => {
  for (const { query, total, hits } of expected) {
    const actual = engine.search(query, 10);
    assert.equal(actual.total, total, query);
    assert.deepEqual(actual.hits.map((hit) => hit.document), hits.map((hit) => hit.document), query);
    actual.hits.forEach((hit, i) => {
      assert.ok(Math.abs(hit.score - hits[i].score) < 1e-9, query);
      assert.deepEqual(hit.title, hits[i].title, query);
      assert.deepEqual(hit.snippet, hits[i].snippet, query);
      assert.deepEqual(
        hit.why.map((part) => [part.clause, part.matched, part.how, part.documentFrequency, part.counts]),
        hits[i].why.map((part) => [part.clause, part.matched, part.how, part.document_frequency, part.counts]),
        query,
      );
    });
  }
});

test("the comparison is not empty", () => {
  assert.ok(expected.filter((answer) => answer.total > 0).length > 200);
  const ways = new Set(expected.flatMap((a) => a.hits.flatMap((hit) => hit.why.map((part) => part.how))));
  assert.deepEqual([...ways].sort(), ["exact", "phrase", "prefix", "typo"]);
});

test("a damaged index is refused", () => {
  const damaged = new Uint8Array(indexFile);
  damaged[damaged.length - 1] ^= 1;
  assert.throws(() => new Index(damaged, docsFile), /damaged/);
});
