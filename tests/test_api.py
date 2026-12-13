import pytest
from conftest import engine_for
from fastapi.testclient import TestClient

from sift.api import create_app


@pytest.fixture
def client():
    return TestClient(create_app(engine_for("the cat sat", "a dog <b>barked</b>")))


def test_health(client):
    assert client.get("/health").json() == {"status": "ok", "documents": 2}


def test_search_explains_itself(client):
    body = client.get("/search", params={"q": "barked"}).json()
    (hit,) = body["hits"]
    assert body["total"] == 1
    assert hit["document"] == 1
    assert hit["why"][0]["score"] == hit["score"]
    assert {"text": "barked", "hit": True} in hit["snippet"]


@pytest.mark.parametrize("params", [{}, {"q": ""}, {"q": "x" * 201}, {"q": "a", "limit": 51}, {"q": "a", "offset": -1}])
def test_bad_requests_are_refused(client, params):
    assert client.get("/search", params=params).status_code == 422


def test_document(client):
    assert client.get("/documents/0").json()["body"] == "the cat sat"
    assert client.get("/documents/2").status_code == 404
    assert client.get("/documents/-1").status_code == 404
