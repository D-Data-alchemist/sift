// Port of sift/fuzzy.py. Works on whole characters, like Python, not UTF-16 halves.

export function allowedTypos(word: string): number {
  const length = [...word].length;
  return length < 4 ? 0 : length < 8 ? 1 : 2;
}

/** One bit per letter used. 32 bits here, not 64: that is what JavaScript has. */
export function letterMask(word: string): number {
  let mask = 0;
  for (const letter of word) mask |= 1 << (letter.codePointAt(0)! % 32);
  return mask;
}

/** False only when the words cannot be within `limit` typos. */
export function mayBeNear(mask: number, other: number, limit: number): boolean {
  let different = mask ^ other;
  let bits = 0;
  for (; different !== 0; bits++) different &= different - 1; // clears the lowest set bit
  return bits <= 2 * limit;
}

/** The edit distance, or null if it is more than `limit`. */
export function distance(first: string, second: string, limit: number): number | null {
  const a = [...first];
  const b = [...second];
  if (Math.abs(a.length - b.length) > limit) return null;

  let beforeLast: number[] = [];
  let last = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    const row = [i];
    for (let j = 1; j <= b.length; j++) {
      let cost = Math.min(last[j] + 1, row[j - 1] + 1, last[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) {
        cost = Math.min(cost, beforeLast[j - 2] + 1);
      }
      row.push(cost);
    }
    if (Math.min(...row) > limit) return null;
    [beforeLast, last] = [last, row];
  }
  return last[b.length] <= limit ? last[b.length] : null;
}
