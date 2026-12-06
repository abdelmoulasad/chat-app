"""
Connexion à la base de données avec SQLAlchemy.
Le même code fonctionne avec SQLite (local) et PostgreSQL (production) :
seule l'URL change.
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings

# SQLite a besoin de cette option car FastAPI utilise plusieurs threads.
# PostgreSQL n'en a pas besoin.
connect_args = (
    {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
)

# pool_pre_ping=True : vérifie que la connexion est encore vivante avant de s'en
# servir (important avec Neon, qui coupe les connexions inactives).
engine = create_engine(
    settings.database_url, connect_args=connect_args, pool_pre_ping=True
)

# Une "session" = une conversation avec la base (requêtes + commit)
SessionLocal = sessionmaker(bind=engine, autoflush=False)


class Base(DeclarativeBase):
    """Classe mère de tous les modèles (tables)."""


def get_db():
    """
    Dépendance FastAPI : ouvre une session pour la durée d'une requête HTTP
    puis la ferme automatiquement (même en cas d'erreur).
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
