"""
Sécurité : hachage des mots de passe (bcrypt) et jetons JWT.

JWT (JSON Web Token) = un "badge" signé par le serveur. Il contient le nom
de l'utilisateur et une date d'expiration. Le serveur n'a rien à stocker :
il lui suffit de vérifier la signature avec sa SECRET_KEY.
"""

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.config import settings


def hash_password(mot_de_passe: str) -> str:
    """Transforme un mot de passe en hash bcrypt (avec un "sel" aléatoire)."""
    hash_bytes = bcrypt.hashpw(mot_de_passe.encode("utf-8"), bcrypt.gensalt())
    return hash_bytes.decode("utf-8")


def verify_password(mot_de_passe: str, hash_stocke: str) -> bool:
    """Compare un mot de passe saisi avec le hash stocké en base."""
    return bcrypt.checkpw(mot_de_passe.encode("utf-8"), hash_stocke.encode("utf-8"))


def create_access_token(username: str) -> str:
    """Crée un JWT signé, valable `access_token_expire_minutes` minutes."""
    expiration = datetime.now(timezone.utc) + timedelta(
        minutes=settings.access_token_expire_minutes
    )
    contenu = {
        "sub": username,
        "exp": expiration,
    }  # sub = "subject" (le propriétaire du jeton)
    return jwt.encode(contenu, settings.secret_key, algorithm=settings.algorithm)


def decode_access_token(token: str) -> str | None:
    """
    Vérifie la signature et l'expiration du jeton.
    Retourne le nom d'utilisateur, ou None si le jeton est invalide/expiré.
    """
    try:
        contenu = jwt.decode(
            token, settings.secret_key, algorithms=[settings.algorithm]
        )
    except jwt.PyJWTError:
        return None
    return contenu.get("sub")
