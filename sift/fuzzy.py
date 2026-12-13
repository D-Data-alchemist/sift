"""Edit distance with a limit: how many typos apart are two words?

Counts insertions, deletions, substitutions and swapped neighbours ("lsit").
It gives up as soon as the answer must be over the limit, because nearly every
word in the vocabulary is nowhere near the query.
"""


def allowed_typos(word: str) -> int:
    """Short words get none: one change to "for" reaches too many real words."""
    if len(word) < 4:
        return 0
    return 1 if len(word) < 8 else 2


def letter_mask(word: str) -> int:
    """One bit per letter used, so two words can be compared in a single step."""
    mask = 0
    for letter in word:
        mask |= 1 << (ord(letter) % 64)
    return mask


def may_be_near(mask: int, other: int, limit: int) -> bool:
    """False only when the words cannot be within `limit` typos.

    One typo adds a letter, removes one, or swaps one for another, so it changes
    at most two bits. More differing bits than that means too many typos.
    """
    return (mask ^ other).bit_count() <= 2 * limit


def distance(a: str, b: str, limit: int) -> int | None:
    """The edit distance, or None if it is more than `limit`."""
    if abs(len(a) - len(b)) > limit:
        return None

    before_last: list[int] = []
    last = list(range(len(b) + 1))
    for i, letter in enumerate(a, start=1):
        row = [i]
        for j, other in enumerate(b, start=1):
            cost = min(
                last[j] + 1,
                row[j - 1] + 1,
                last[j - 1] + (letter != other),
            )
            if i > 1 and j > 1 and letter == b[j - 2] and a[i - 2] == other:
                cost = min(cost, before_last[j - 2] + 1)
            row.append(cost)
        if min(row) > limit:
            return None
        before_last, last = last, row
    return last[-1] if last[-1] <= limit else None
