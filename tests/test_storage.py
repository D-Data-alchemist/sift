import pytest
from conftest import engine_for

from sift import storage


@pytest.fixture
def folder(tmp_path):
    storage.save(engine_for("cat sat", "dog").index, tmp_path)
    return tmp_path


def change(path, position, value):
    data = bytearray(path.read_bytes())
    data[position] = value
    path.write_bytes(data)


def test_rejects_other_files(folder):
    (folder / "index.sift").write_bytes(b"not an index at all")
    with pytest.raises(storage.IndexFormatError, match="not a sift index"):
        storage.load(folder)


def test_rejects_another_version(folder):
    change(folder / "index.sift", 4, 99)
    with pytest.raises(storage.IndexFormatError, match="version 99"):
        storage.load(folder)


def test_rejects_damage(folder):
    change(folder / "index.sift", -1, 99)
    with pytest.raises(storage.IndexFormatError, match="damaged"):
        storage.load(folder)


def test_rejects_documents_from_another_build(folder):
    (folder / "docs.json").write_text("[]")
    with pytest.raises(storage.IndexFormatError, match="different build"):
        storage.load(folder)
