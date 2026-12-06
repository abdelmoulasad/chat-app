"""
Service "messages" : toute la logique base de données liée aux messages.
Les routeurs restent ainsi courts et lisibles (séparation des responsabilités).
"""

from datetime import timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app import models, schemas

MAX_MESSAGE_LENGTH = 1000  # longueur maximale d'un message


def to_schema(message: models.Message) -> schemas.MessageOut:
    """
    Convertit un Message SQLAlchemy en schéma de sortie.
    SQLite renvoie des dates "naïves" (sans fuseau) : on force UTC pour que
    le navigateur affiche la bonne heure locale.
    """
    date = message.created_at
    if date.tzinfo is None:
        date = date.replace(tzinfo=timezone.utc)
    return schemas.MessageOut(
        id=message.id,
        content=message.content,
        username=message.user.username,
        room_id=message.room_id,
        created_at=date,
    )


def create_message(
    db: Session, user_id: int, room_id: int, content: str
) -> models.Message:
    """Enregistre un nouveau message en base."""
    message = models.Message(content=content, user_id=user_id, room_id=room_id)
    db.add(message)
    db.commit()
    db.refresh(message)
    return message


def get_history(db: Session, room_id: int, limit: int = 50) -> list[schemas.MessageOut]:
    """Retourne les `limit` derniers messages d'un salon, du plus ancien au plus récent."""
    requete = (
        select(models.Message)
        .where(models.Message.room_id == room_id)
        .options(
            joinedload(models.Message.user)
        )  # charge l'auteur en une seule requête
        .order_by(models.Message.id.desc())
        .limit(limit)
    )
    messages = db.scalars(requete).all()
    return [to_schema(m) for m in reversed(messages)]
