"""
Configuration de l'application.

Toutes les valeurs sensibles (clé secrète, URL de la base) viennent des
VARIABLES D'ENVIRONNEMENT ou du fichier .env. Il n'y a AUCUN secret dans le code.
"""

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # On dit à pydantic de lire le fichier .env (et d'ignorer les variables inconnues)
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Obligatoire : si SECRET_KEY est absente, l'application refuse de démarrer.
    secret_key: str

    # SQLite par défaut en local, PostgreSQL en production (via la variable DATABASE_URL)
    database_url: str = "sqlite:///./chat.db"

    # Paramètres du JWT
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    @field_validator("database_url")
    @classmethod
    def corriger_url_postgres(cls, valeur: str) -> str:
        """
        Render / Neon / Supabase fournissent une URL qui commence par
        'postgres://' ou 'postgresql://'. SQLAlchemy a besoin de savoir quel
        pilote utiliser : on ajoute '+psycopg2'.
        """
        if valeur.startswith("postgres://"):
            return valeur.replace("postgres://", "postgresql+psycopg2://", 1)
        if valeur.startswith("postgresql://"):
            return valeur.replace("postgresql://", "postgresql+psycopg2://", 1)
        return valeur


# Objet unique importé partout : "from app.config import settings"
settings = Settings()
