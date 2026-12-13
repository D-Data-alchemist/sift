// Port of sift/query.py.

import { words } from "./tokenizer.ts";

export type Clause = { kind: "word" | "prefix" | "phrase"; words: string[]; required: boolean };

const PART = /"([^"]*)"|([^ \t\r\n"]+)/g;
const MAX_CLAUSES = 32;

export function parse(query: string): Clause[] {
  const clauses = new Map<string, Clause>(); // keyed, so repeating a word adds nothing
  for (const [, quoted, bare] of query.normalize("NFC").matchAll(PART)) {
    const found = words(quoted ?? bare);
    if (found.length === 0) continue;
    const clause: Clause =
      quoted !== undefined
        ? { kind: "phrase", words: found, required: true }
        : found.length > 1
          ? { kind: "phrase", words: found, required: false }
          : { kind: bare.endsWith("*") ? "prefix" : "word", words: found, required: false };
    const key = JSON.stringify(clause);
    if (!clauses.has(key)) clauses.set(key, clause);
  }
  return [...clauses.values()].slice(0, MAX_CLAUSES);
}
