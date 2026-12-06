"""
Dépendances FastAPI réutilisables : "qui est l'utilisateur connecté ?"
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.database import get_db
from app.security import decode_access_token

# Lit l'en-tête HTTP:  Authorization: Bearer <jeton>
# auto_error=False : c'est NOUS qui renvoyons l'erreur 401 (comportement prévisible)
bearer_scheme = HTTPBearer(auto_error=False)


def get_user_from_token(token: str, db: Session) -> models.User | None:
    """Retrouve l'utilisateur à partir d'un jeton (utilisé par HTTP ET WebSocket)."""
    username = decode_access_token(token)
    if username is None:
        return None
    return db.scalar(select(models.User).where(models.User.username == username))


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> models.User:
    """Protège une route : sans jeton valide -> erreur 401."""
    erreur = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentification requise",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise erreur
    user = get_user_from_token(credentials.credentials, db)
    if user is None:
        raise erreur
    return user
