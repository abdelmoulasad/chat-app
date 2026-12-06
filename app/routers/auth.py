"""
Routes d'authentification :
  POST /api/auth/register  -> créer un compte
  POST /api/auth/login     -> obtenir un jeton JWT
  GET  /api/auth/me        -> savoir qui je suis (route protégée)

DÉCONNEXION : avec JWT le serveur ne garde pas de session. Se déconnecter
consiste donc, côté client, à SUPPRIMER le jeton (voir chat.js, partie 2).
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db
from app.dependencies import get_current_user
from app.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["Authentification"])


@router.post("/register", response_model=schemas.UserOut, status_code=201)
def register(donnees: schemas.UserCreate, db: Session = Depends(get_db)):
    # 1. Le nom est-il déjà pris ?
    existant = db.scalar(
        select(models.User).where(models.User.username == donnees.username)
    )
    if existant:
        raise HTTPException(status_code=409, detail="Ce nom d'utilisateur existe déjà")

    # 2. On enregistre l'utilisateur avec le mot de passe HACHÉ
    user = models.User(
        username=donnees.username, hashed_password=hash_password(donnees.password)
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        # Cas rare : deux inscriptions identiques exactement au même moment
        db.rollback()
        raise HTTPException(status_code=409, detail="Ce nom d'utilisateur existe déjà")
    db.refresh(user)
    return user


@router.post("/login", response_model=schemas.Token)
def login(donnees: schemas.UserLogin, db: Session = Depends(get_db)):
    user = db.scalar(
        select(models.User).where(models.User.username == donnees.username)
    )

    # Message volontairement identique dans les deux cas : on ne révèle pas
    # si c'est le nom ou le mot de passe qui est faux.
    if user is None or not verify_password(donnees.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Identifiants invalides")

    return schemas.Token(
        access_token=create_access_token(user.username), username=user.username
    )


@router.get("/me", response_model=schemas.UserOut)
def me(utilisateur: models.User = Depends(get_current_user)):
    return utilisateur
