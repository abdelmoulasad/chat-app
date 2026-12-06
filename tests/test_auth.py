"""Tests : inscription, connexion, routes protégées."""

import pytest
from starlette.websockets import WebSocketDisconnect

UTILISATEUR = {"username": "alice", "password": "motdepasse123"}


def test_inscription_puis_connexion(client):
    # 1. Inscription
    reponse = client.post("/api/auth/register", json=UTILISATEUR)
    assert reponse.status_code == 201
    assert reponse.json()["username"] == "alice"
    assert "password" not in reponse.json()  # le mot de passe n'est jamais renvoyé

    # 2. Connexion
    reponse = client.post("/api/auth/login", json=UTILISATEUR)
    assert reponse.status_code == 200
    jeton = reponse.json()["access_token"]
    assert jeton

    # 3. Route protégée avec le jeton
    reponse = client.get("/api/auth/me", headers={"Authorization": f"Bearer {jeton}"})
    assert reponse.status_code == 200
    assert reponse.json()["username"] == "alice"


def test_inscription_en_double_refusee(client):
    client.post("/api/auth/register", json=UTILISATEUR)
    reponse = client.post("/api/auth/register", json=UTILISATEUR)
    assert reponse.status_code == 409


def test_connexion_mauvais_mot_de_passe(client):
    client.post("/api/auth/register", json=UTILISATEUR)
    reponse = client.post(
        "/api/auth/login", json={"username": "alice", "password": "mauvais-mdp"}
    )
    assert reponse.status_code == 401


def test_route_protegee_sans_jeton(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/rooms").status_code == 401


def test_websocket_refuse_sans_jeton_valide(client):
    # Un jeton invalide doit empêcher la connexion WebSocket
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws/1?token=jeton-bidon"):
            pass
