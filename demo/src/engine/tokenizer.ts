// Port of sift/tokenizer.py. A token is a run of letters or digits.

export type Token = { text: string; start: number; end: number };

const WORD = /[\p{L}\p{N}]+/gu;

export function tokenize(text: string): Token[] {
  return Array.from(text.matchAll(WORD), (match) => ({
    text: match[0].toLowerCase(),
    start: match.index,
    end: match.index + match[0].length,
  }));
}

export function words(text: string): string[] {
  return tokenize(text).map((token) => token.text);
}
