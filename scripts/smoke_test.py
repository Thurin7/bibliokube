"""Vérifie qu'une installation fonctionne de bout en bout.

Usage : python scripts/smoke_test.py http://localhost:8080
Utilise seulement la bibliothèque standard de Python.
"""

import json
import secrets
import sys
import urllib.parse
import urllib.request

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8080"


def call(method, path, token=None, body=None, form=None):
    headers = {}
    data = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    if form is not None:
        data = urllib.parse.urlencode(form).encode()
    request = urllib.request.Request(BASE + path, data, headers, method=method)
    # urlopen lève une exception si le code HTTP est une erreur (4xx ou 5xx) :
    # le script s'arrête alors avec un code non nul et le pipeline échoue.
    with urllib.request.urlopen(request, timeout=15) as response:
        return response.read()


def check(label, condition):
    print(("OK    " if condition else "ECHEC ") + label)
    if not condition:
        sys.exit(1)


check("le front répond", b"BiblioKube" in call("GET", "/"))

books = json.loads(call("GET", "/api/catalog/suggestions"))
check("catalog renvoie des livres", len(books) > 0)

account = {"username": f"test{secrets.token_hex(4)}", "password": secrets.token_hex(8)}
call("POST", "/api/auth/register", body=account)
token = json.loads(call("POST", "/api/auth/login", form=account))["access_token"]
check("auth crée un compte et un jeton", token)

entry = json.loads(call("POST", "/api/reading/entries", token, books[0]))
url = f"/api/reading/entries/{entry['id']}"
call("PATCH", url, token, {"status": "lu"})
saved = json.loads(call("GET", "/api/reading/entries", token))
check("reading enregistre un livre", [e["status"] for e in saved] == ["lu"])

call("DELETE", url, token)
check("reading supprime un livre", json.loads(call("GET", "/api/reading/entries", token)) == [])
