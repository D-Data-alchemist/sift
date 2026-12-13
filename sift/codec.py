"""Variable-length integers: small numbers take one byte, large ones take more.

Each byte carries seven bits of the number, lowest bits first. The top bit says
whether another byte follows. Sorted lists are stored as gaps, which keeps the
numbers small enough for this to pay off.
"""

from collections.abc import Iterable


def write_varint(out: bytearray, value: int) -> None:
    if value < 0:
        raise ValueError("varints cannot hold negative numbers")
    while value > 0x7F:
        out.append((value & 0x7F) | 0x80)
        value >>= 7
    out.append(value)


def write_deltas(out: bytearray, ascending: Iterable[int]) -> None:
    """Write how many numbers there are, then the gap before each one."""
    numbers = list(ascending)
    write_varint(out, len(numbers))
    previous = 0
    for number in numbers:
        write_varint(out, number - previous)
        previous = number


class Reader:
    """Reads the same values back, in the same order."""

    def __init__(self, data: bytes, position: int = 0) -> None:
        self.data = data
        self.position = position

    def varint(self) -> int:
        value = shift = 0
        while True:
            byte = self.data[self.position]
            self.position += 1
            value |= (byte & 0x7F) << shift
            if byte < 0x80:
                return value
            shift += 7

    def deltas(self) -> tuple[int, ...]:
        count = self.varint()
        numbers = []
        current = 0
        for _ in range(count):
            current += self.varint()
            numbers.append(current)
        return tuple(numbers)

    def take(self, length: int) -> bytes:
        chunk = self.data[self.position : self.position + length]
        self.position += length
        return chunk
