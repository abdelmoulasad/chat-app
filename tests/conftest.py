"""
Configuration des tests.
On définit les variables d'environnement AVANT d'importer l'application, pour
utiliser une base SQLite de test et ne jamais toucher aux vraies données.
"""

import os

os.environ["SECRET_KEY"] = "cle-secrete-uniquement-pour-les-tests"
os.environ["DATABASE_URL"] = "sqlite:///./test_chat.db"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture()
def client():
    """Fournit un client de test avec une base VIDE pour chaque test."""
    Base.metadata.drop_all(bind=engine)
    with TestClient(app) as c:  # le "with" déclenche le démarrage (création des tables)
        yield c
