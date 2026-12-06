"""
Schémas Pydantic = VALIDATION des données qui entrent et sortent de l'API.
Si une donnée ne respecte pas les règles, FastAPI répond automatiquement
par une erreur 422 sans exécuter notre code.
"""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator


def _verifier_limite_bcrypt(mot_de_passe: str) -> str:
    """bcrypt ne gère que 72 OCTETS (un caractère accentué peut en faire 2)."""
    if len(mot_de_passe.encode("utf-8")) > 72:
        raise ValueError("Le mot de passe ne doit pas dépasser 72 octets")
    return mot_de_passe


# ---------- Utilisateurs ----------
class UserCreate(BaseModel):
    # Seuls lettres, chiffres et _ sont autorisés : cela limite les risques d'injection
    username: str = Field(min_length=3, max_length=30, pattern=r"^[A-Za-z0-9_]+$")
    password: str = Field(min_length=6, max_length=72)

    @field_validator("password")
    @classmethod
    def valider_mdp(cls, valeur: str) -> str:
        return _verifier_limite_bcrypt(valeur)


class UserLogin(BaseModel):
    username: str = Field(max_length=30)
    password: str = Field(max_length=72)

    @field_validator("password")
    @classmethod
    def valider_mdp(cls, valeur: str) -> str:
        return _verifier_limite_bcrypt(valeur)


class UserOut(BaseModel):
    """Ce qu'on renvoie au client : jamais le mot de passe, même haché."""

    model_config = ConfigDict(
        from_attributes=True
    )  # permet de lire un objet SQLAlchemy

    id: int
    username: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str


# ---------- Salons ----------
class RoomCreate(BaseModel):
    # strip_whitespace : supprime les espaces au début et à la fin
    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)
    ]


class RoomOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


# ---------- Messages ----------
class MessageOut(BaseModel):
    id: int
    content: str
    username: str
    room_id: int
    created_at: datetime
