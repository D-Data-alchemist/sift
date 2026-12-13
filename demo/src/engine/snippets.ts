// Port of sift/snippets.py. Returns segments, never HTML.

import { tokenize, type Token } from "./tokenizer.ts";

const WINDOW = 32;
const LEAD = 5;

export type Segment = { text: string; hit: boolean };

export function highlight(text: string, sought: string[][]): Segment[] {
  const tokens = tokenize(text);
  return segments(text, tokens, label(tokens, sought), 0, text.length);
}

export function snippet(text: string, sought: string[][]): Segment[] {
  const tokens = tokenize(text);
  if (tokens.length === 0) return [];
  const labels = label(tokens, sought);

  let best = 0;
  let bestDifferent = 0;
  let bestTotal = 0;
  for (const place of inOrder(labels)) {
    const start = Math.max(0, Math.min(place - LEAD, tokens.length - WINDOW));
    const inside: number[] = [];
    for (let i = start; i < start + WINDOW; i++) {
      const found = labels.get(i);
      if (found !== undefined) inside.push(found);
    }
    const different = new Set(inside).size;
    if (different > bestDifferent || (different === bestDifferent && inside.length > bestTotal)) {
      [best, bestDifferent, bestTotal] = [start, different, inside.length];
    }
  }

  const last = Math.min(best + WINDOW, tokens.length) - 1;
  const start = best === 0 ? 0 : tokens[best].start;
  const end = last === tokens.length - 1 ? text.length : tokens[last].end;
  const result = segments(text, tokens, labels, start, end);
  if (start > 0) result.unshift({ text: "… ", hit: false });
  if (end < text.length) result.push({ text: " …", hit: false });
  return result;
}

function inOrder(labels: Map<number, number>): number[] {
  return [...labels.keys()].sort((a, b) => a - b);
}

function label(tokens: Token[], sought: string[][]): Map<number, number> {
  const labels = new Map<number, number>();
  sought.forEach((phrase, number) => {
    for (let start = 0; start + phrase.length <= tokens.length; start++) {
      if (!phrase.every((word, i) => tokens[start + i].text === word)) continue;
      for (let i = start; i < start + phrase.length; i++) {
        if (!labels.has(i)) labels.set(i, number);
      }
    }
  });
  return labels;
}

function segments(
  text: string, tokens: Token[], labels: Map<number, number>, start: number, end: number,
): Segment[] {
  const result: Segment[] = [];
  let cursor = start;
  for (const place of inOrder(labels)) {
    const token = tokens[place];
    if (token.start < start || token.end > end) continue;
    if (token.start > cursor) result.push({ text: text.slice(cursor, token.start), hit: false });
    result.push({ text: text.slice(token.start, token.end), hit: true });
    cursor = token.end;
  }
  if (cursor < end) result.push({ text: text.slice(cursor, end), hit: false });
  return result;
}
