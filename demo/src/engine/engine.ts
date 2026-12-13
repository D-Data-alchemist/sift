// Port of sift/engine.py: the same matching and the same BM25F arithmetic in the
// same order. test/parity.test.ts checks that the two agree.

import { allowedTypos, distance, letterMask, mayBeNear } from "./fuzzy.ts";
import { parse, type Clause } from "./query.ts";
import { highlight, snippet, type Segment } from "./snippets.ts";
import { FIELDS, type Index, type Positions } from "./storage.ts";

const K1 = 1.2;
export const WEIGHTS = [3, 1, 1];
const B = [0.3, 0.3, 0.75];

const PREFIX_BOOST = 0.8;
const TYPO_BOOST = 0.6;
const MAX_EXPANSIONS = 20;
const MIN_PREFIX = 3;

export type How = "exact" | "phrase" | "prefix" | "typo";

export type Contribution = {
  clause: string;
  matched: string[];
  how: How;
  documentFrequency: number;
  idf: number;
  counts: number[];
  boost: number;
  score: number;
};

export type Hit = {
  document: number;
  score: number;
  why: Contribution[];
  title: Segment[];
  snippet: Segment[];
};

export type Results = { total: number; hits: Hit[] };

type Candidate = { matched: string[]; how: How; boost: number; postings: Map<number, Positions> };

export class Engine {
  index: Index;
  private masks: number[];

  constructor(index: Index) {
    this.index = index;
    this.masks = index.terms.map(letterMask);
  }

  search(query: string, limit = 10): Results {
    const clauses = parse(query);
    const matches = clauses.map((clause) => this.match(clause));

    let found = new Set(matches.flatMap((match) => [...match.keys()]));
    clauses.forEach((clause, i) => {
      if (clause.required) found = new Set([...found].filter((document) => matches[i].has(document)));
    });

    const ranked = [...found].map((document) => {
      const why = matches.flatMap((match) => match.get(document) ?? []);
      return { document, why, score: why.reduce((sum, part) => sum + part.score, 0) };
    });
    ranked.sort((a, b) => b.score - a.score || a.document - b.document);

    const hits = ranked.slice(0, limit).map((row) => {
      const text = this.index.documents[row.document];
      const sought = row.why.map((part) => part.matched);
      return { ...row, title: highlight(text.title, sought), snippet: snippet(text.body, sought) };
    });
    return { total: ranked.length, hits };
  }

  /** The best-scoring way each document satisfies the clause. */
  private match(clause: Clause): Map<number, Contribution> {
    const best = new Map<number, Contribution>();
    for (const candidate of this.candidates(clause)) {
      for (const part of this.score(clause, candidate)) {
        const current = best.get(part.document);
        if (!current || part.contribution.score > current.score) best.set(part.document, part.contribution);
      }
    }
    return best;
  }

  private candidates(clause: Clause): Candidate[] {
    if (clause.kind === "phrase") {
      const postings = this.phrase(clause.words);
      return postings.size ? [{ matched: clause.words, how: "phrase", boost: 1, postings }] : [];
    }

    const word = clause.words[0];
    const number = this.index.find(word);
    if (clause.kind === "word" && number !== undefined) return [this.single(number, "exact", 1)];

    if (clause.kind === "prefix" || [...word].length >= MIN_PREFIX) {
      const numbers = this.commonest(this.index.withPrefix(word).map((number) => ({ typos: 0, number })));
      if (numbers.length || clause.kind === "prefix") {
        return numbers.map(({ number }) => this.single(number, "prefix", PREFIX_BOOST));
      }
    }

    const limit = allowedTypos(word);
    const mask = letterMask(word);
    const near = this.index.terms.flatMap((term, number) => {
      if (!mayBeNear(mask, this.masks[number], limit)) return [];
      const typos = distance(word, term, limit);
      return typos === null ? [] : [{ typos, number }];
    });
    return this.commonest(near).map(({ typos, number }) => this.single(number, "typo", TYPO_BOOST ** typos));
  }

  private commonest(numbers: { typos: number; number: number }[]) {
    const { frequencies } = this.index;
    return numbers
      .sort((a, b) => a.typos - b.typos || frequencies[b.number] - frequencies[a.number] || a.number - b.number)
      .slice(0, MAX_EXPANSIONS);
  }

  private single(number: number, how: How, boost: number): Candidate {
    return { matched: [this.index.terms[number]], how, boost, postings: this.index.read(number) };
  }

  private phrase(phrase: string[]): Map<number, Positions> {
    const found = new Map<number, Positions>();
    const numbers = phrase.map((word) => this.index.find(word));
    if (numbers.includes(undefined)) return found;

    const [first, ...rest] = numbers.map((number) => this.index.read(number!));
    for (const [document, fields] of first) {
      if (!rest.every((postings) => postings.has(document))) continue;
      const starts = fields.map((positions, field) =>
        positions.filter((start) =>
          rest.every((postings, i) => postings.get(document)![field].includes(start + i + 1)),
        ),
      );
      if (starts.some((places) => places.length)) found.set(document, starts);
    }
    return found;
  }

  private score(clause: Clause, candidate: Candidate) {
    const frequency = candidate.postings.size;
    const idf = Math.log(1 + (this.index.documents.length - frequency + 0.5) / (frequency + 0.5));
    return Array.from(candidate.postings, ([document, positions]) => {
      const counts = positions.map((places) => places.length);
      const contribution: Contribution = {
        clause: clause.words.join(" "),
        matched: candidate.matched,
        how: candidate.how,
        documentFrequency: frequency,
        idf,
        counts,
        boost: candidate.boost,
        score: candidate.boost * idf * this.saturated(document, counts),
      };
      return { document, contribution };
    });
  }

  private saturated(document: number, counts: number[]): number {
    let weighted = 0;
    for (let field = 0; field < FIELDS.length; field++) {
      if (counts[field]) {
        const relative = this.index.lengths[document][field] / this.index.averageLengths[field];
        weighted += (WEIGHTS[field] * counts[field]) / (1 - B[field] + B[field] * relative);
      }
    }
    return (weighted * (K1 + 1)) / (weighted + K1);
  }
}
