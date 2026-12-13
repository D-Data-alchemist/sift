"""Save an index to a folder and load it back.

index.sift  the binary index
docs.json   the original text, needed for titles and snippets

Layout of index.sift (integers after the header are varints):

    header    "SIFT", version, checksum of the rest, checksum of docs.json
    lengths   document count, then the words in each field of each document
    terms     term count, then per term: letters shared with the previous term,
              new bytes, document frequency, size of its postings
    postings  per term and document: gap from the previous document, then for
              each field the number of positions and the gaps between them

The same two files are what the browser demo loads.
"""

import json
import os
import struct
from pathlib import Path
from zlib import crc32

from sift.codec import Reader, write_varint
from sift.index import FIELDS, Document, Index

MAGIC = b"SIFT"
VERSION = 1
HEADER = struct.Struct("<4sHII")


class IndexFormatError(Exception):
    """The files are not an index this version can read."""


def encode(index: Index, docs_checksum: int) -> bytes:
    out = bytearray()
    write_varint(out, len(index.documents))
    for lengths in index.lengths:
        for length in lengths:
            write_varint(out, length)

    write_varint(out, len(index.terms))
    ends = [*index.offsets[1:], len(index.postings)]
    previous = b""
    for number, term in enumerate(index.terms):
        encoded = term.encode()
        shared = len(os.path.commonprefix([previous, encoded]))
        write_varint(out, shared)
        write_varint(out, len(encoded) - shared)
        out += encoded[shared:]
        write_varint(out, index.frequencies[number])
        write_varint(out, ends[number] - index.offsets[number])
        previous = encoded

    out += index.postings
    return HEADER.pack(MAGIC, VERSION, crc32(out), docs_checksum) + out


def decode(data: bytes, docs_json: bytes) -> Index:
    if len(data) < HEADER.size or data[:4] != MAGIC:
        raise IndexFormatError("not a sift index")
    _, version, checksum, docs_checksum = HEADER.unpack_from(data)
    if version != VERSION:
        raise IndexFormatError(f"index is version {version}, this program reads {VERSION}")
    if crc32(data[HEADER.size :]) != checksum:
        raise IndexFormatError("index is damaged, build it again")
    if crc32(docs_json) != docs_checksum:
        raise IndexFormatError("docs.json belongs to a different build")

    reader = Reader(data, HEADER.size)
    lengths = [tuple(reader.varint() for _ in FIELDS) for _ in range(reader.varint())]

    terms, frequencies, offsets = [], [], []
    previous = b""
    offset = 0
    for _ in range(reader.varint()):
        shared = reader.varint()
        previous = previous[:shared] + reader.take(reader.varint())
        terms.append(previous.decode())
        frequencies.append(reader.varint())
        offsets.append(offset)
        offset += reader.varint()

    documents = [Document(**fields) for fields in json.loads(docs_json)]
    return Index(documents, lengths, terms, frequencies, offsets, data[reader.position :])


def save(index: Index, folder: Path) -> None:
    docs_json = json.dumps(
        [document.to_dict() for document in index.documents],
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode()
    folder.mkdir(parents=True, exist_ok=True)
    _replace(folder / "docs.json", docs_json)
    _replace(folder / "index.sift", encode(index, crc32(docs_json)))


def load(folder: Path) -> Index:
    return decode((folder / "index.sift").read_bytes(), (folder / "docs.json").read_bytes())


def _replace(path: Path, data: bytes) -> None:
    """Write beside the old file and swap, so a crash never leaves half a file."""
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(data)
    os.replace(temporary, path)
