"""Service catalog : recherche de livres via l'API publique Open Library.

Ce service n'a pas de base de données. Il est « stateless » : on peut ajouter
ou supprimer des réplicas sans rien perdre.
"""

import os
import time

import httpx
from fastapi import Depends, FastAPI, HTTPException, Query

from .suggestions import SUGGESTIONS

OPENLIBRARY_URL = os.getenv("OPENLIBRARY_URL", "https://openlibrary.org")
# Open Library demande aux applications de s'identifier.
USER_AGENT = os.getenv("USER_AGENT", "BiblioKube (projet etudiant)")

CACHE_SECONDS = 600
CACHE_MAX_ENTRIES = 500
# Cache en mémoire : { recherche: (heure d'enregistrement, livres) }
cache: dict[str, tuple[float, list[dict]]] = {}

app = FastAPI(title="Service catalog")


async def get_http_client():
    """Client HTTP injecté dans la route, remplacé par un faux dans les tests."""
    async with httpx.AsyncClient(
        base_url=OPENLIBRARY_URL,
        headers={"User-Agent": USER_AGENT},
        timeout=15,
    ) as client:
        yield client


def to_book(doc: dict) -> dict:
    """Ne garde que les champs utiles d'un résultat Open Library."""
    return {
        "key": doc["key"],
        "title": doc["title"],
        "author": ", ".join(doc.get("author_name", [])[:2]) or "Auteur inconnu",
        "year": doc.get("first_publish_year"),
        "cover_id": doc.get("cover_i"),
    }


@app.get("/healthz")
def healthz():
    # Sert de liveness et de readiness. Open Library n'est pas testé ici : une
    # panne de cette API externe ne doit pas faire redémarrer nos pods.
    return {"status": "ok"}


@app.get("/suggestions")
def suggestions():
    """Livres affichés à l'accueil, disponibles même si Open Library est en panne."""
    return SUGGESTIONS


@app.get("/search")
async def search(
    q: str = Query(min_length=2, max_length=100),
    client: httpx.AsyncClient = Depends(get_http_client),
):
    key = q.strip().lower()
    if key in cache and time.monotonic() - cache[key][0] < CACHE_SECONDS:
        return cache[key][1]

    try:
        response = await client.get(
            "/search.json",
            params={
                "q": key,
                "fields": "key,title,author_name,first_publish_year,cover_i",
                "limit": 12,
            },
        )
        response.raise_for_status()
    except httpx.HTTPError:  # délai dépassé, réseau coupé ou erreur 4xx/5xx
        raise HTTPException(502, "Open Library ne répond pas. Réessaie dans un instant.")

    books = [to_book(doc) for doc in response.json()["docs"]]
    if len(cache) >= CACHE_MAX_ENTRIES:
        cache.clear()  # évite que la mémoire du pod grossisse sans limite
    cache[key] = (time.monotonic(), books)
    return books
