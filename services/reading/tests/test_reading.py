import os

import jwt

LIVRE = {"key": "classique/candide", "title": "Candide", "author": "Voltaire", "year": 1759}


def jeton(username, secret=None):
    """Fabrique le même jeton que le service auth."""
    token = jwt.encode({"sub": username}, secret or os.environ["JWT_SECRET"], "HS256")
    return {"Authorization": f"Bearer {token}"}


def test_sondes(client):
    assert client.get("/healthz").status_code == 200
    assert client.get("/readyz").status_code == 200


def test_ajouter_modifier_supprimer(client):
    paul = jeton("paul")
    livre = client.post("/entries", json=LIVRE, headers=paul)
    assert livre.status_code == 201
    assert livre.json()["status"] == "a_lire"

    url = f"/entries/{livre.json()['id']}"
    modifie = client.patch(url, json={"status": "lu"}, headers=paul)
    assert modifie.json()["status"] == "lu"

    assert client.delete(url, headers=paul).status_code == 204
    assert client.get("/entries", headers=paul).json() == []


def test_pas_de_doublon(client):
    paul = jeton("paul")
    client.post("/entries", json=LIVRE, headers=paul)
    assert client.post("/entries", json=LIVRE, headers=paul).status_code == 409


def test_chacun_sa_liste(client):
    entry_id = client.post("/entries", json=LIVRE, headers=jeton("paul")).json()["id"]
    lea = jeton("lea")
    assert client.get("/entries", headers=lea).json() == []
    assert client.delete(f"/entries/{entry_id}", headers=lea).status_code == 404
    assert (
        client.patch(f"/entries/{entry_id}", json={"status": "lu"}, headers=lea).status_code
        == 404
    )


def test_statut_inconnu(client):
    paul = jeton("paul")
    entry_id = client.post("/entries", json=LIVRE, headers=paul).json()["id"]
    reponse = client.patch(f"/entries/{entry_id}", json={"status": "perdu"}, headers=paul)
    assert reponse.status_code == 422


def test_jeton_obligatoire_et_verifie(client):
    assert client.get("/entries").status_code == 401
    faux = jeton("paul", secret="un-autre-secret-que-celui-du-service")
    assert client.get("/entries", headers=faux).status_code == 401
