"""Open Library est simulé : les tests passent même sans connexion Internet."""

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app, cache, get_http_client

REPONSE = {
    "docs": [
        {
            "key": "/works/OL1W",
            "title": "Un livre complet",
            "author_name": ["A", "B", "C"],
            "first_publish_year": 1950,
            "cover_i": 42,
        },
        {"key": "/works/OL2W", "title": "Un livre sans détails"},
    ]
}


@pytest.fixture
def api():
    """Renvoie (client de test, liste des appels reçus par le faux Open Library)."""
    appels = []

    def faux_open_library(request: httpx.Request) -> httpx.Response:
        appels.append(request)
        if request.url.params["q"] == "panne":
            return httpx.Response(503)
        return httpx.Response(200, json=REPONSE)

    async def faux_client():
        transport = httpx.MockTransport(faux_open_library)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
            yield c

    cache.clear()
    app.dependency_overrides[get_http_client] = faux_client
    yield TestClient(app), appels
    app.dependency_overrides.clear()


def test_sonde_et_suggestions(api):
    client, _ = api
    assert client.get("/healthz").status_code == 200
    livres = client.get("/suggestions").json()
    assert len({livre["key"] for livre in livres}) == len(livres) == 8


def test_recherche_simplifie_les_resultats(api):
    client, _ = api
    complet, partiel = client.get("/search", params={"q": "livre"}).json()
    assert complet == {
        "key": "/works/OL1W",
        "title": "Un livre complet",
        "author": "A, B",
        "year": 1950,
        "cover_id": 42,
    }
    assert partiel["author"] == "Auteur inconnu"
    assert partiel["year"] is None


def test_cache_evite_un_second_appel(api):
    client, appels = api
    client.get("/search", params={"q": "Hugo"})
    client.get("/search", params={"q": " hugo "})
    assert len(appels) == 1


def test_panne_open_library(api):
    client, _ = api
    assert client.get("/search", params={"q": "panne"}).status_code == 502
    assert "panne" not in cache


def test_recherche_trop_courte(api):
    client, _ = api
    assert client.get("/search", params={"q": "a"}).status_code == 422
