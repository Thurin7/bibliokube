from sqlmodel import select

from app.database import get_session
from app.main import User, app

COMPTE = {"username": "Paul", "password": "motdepasse"}


def inscrire(client):
    return client.post("/register", json=COMPTE)


def test_sondes(client):
    assert client.get("/healthz").status_code == 200
    assert client.get("/readyz").status_code == 200


def test_parcours_complet(client):
    assert inscrire(client).json() == {"username": "paul"}

    jeton = client.post("/login", data=COMPTE).json()["access_token"]
    reponse = client.get("/me", headers={"Authorization": f"Bearer {jeton}"})
    assert reponse.json() == {"username": "paul"}


def test_mot_de_passe_jamais_en_clair(client):
    inscrire(client)
    session = next(app.dependency_overrides[get_session]())
    user = session.exec(select(User)).one()
    assert user.password_hash.startswith("$2b$")
    assert COMPTE["password"] not in user.password_hash


def test_nom_deja_pris(client):
    inscrire(client)
    assert inscrire(client).status_code == 409


def test_mauvais_mot_de_passe(client):
    inscrire(client)
    for mauvais in ("autrechose", "x" * 100):
        reponse = client.post("/login", data={"username": "paul", "password": mauvais})
        assert reponse.status_code == 401


def test_inscription_invalide(client):
    for corps in (
        {"username": "ab", "password": "motdepasse"},
        {"username": "paul", "password": "court"},
        {"username": "paul", "password": "é" * 40},  # 80 octets
    ):
        assert client.post("/register", json=corps).status_code == 422


def test_jeton_invalide(client):
    assert client.get("/me").status_code == 401
    reponse = client.get("/me", headers={"Authorization": "Bearer faux"})
    assert reponse.status_code == 401
