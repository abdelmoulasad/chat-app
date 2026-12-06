"""
Routes des salons de discussion (toutes protégées par le jeton JWT) :
  GET  /api/rooms                    -> liste des salons
  POST /api/rooms                    -> créer un salon
  GET  /api/rooms/{id}/messages      -> historique d'un salon
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db
from app.dependencies import get_current_user
from app.services import message_service

# dependencies=[...] : applique la vérification du jeton à TOUTES les routes de ce routeur
router = APIRouter(
    prefix="/api/rooms",
    tags=["Salons"],
    dependencies=[Depends(get_current_user)],
)


@router.get("", response_model=list[schemas.RoomOut])
def list_rooms(db: Session = Depends(get_db)):
    return db.scalars(select(models.Room).order_by(models.Room.name)).all()


@router.post("", response_model=schemas.RoomOut, status_code=201)
def create_room(donnees: schemas.RoomCreate, db: Session = Depends(get_db)):
    existant = db.scalar(select(models.Room).where(models.Room.name == donnees.name))
    if existant:
        raise HTTPException(status_code=409, detail="Ce salon existe déjà")

    room = models.Room(name=donnees.name)
    db.add(room)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Ce salon existe déjà")
    db.refresh(room)
    return room


@router.get("/{room_id}/messages", response_model=list[schemas.MessageOut])
def room_history(
    room_id: int,
    limit: int = Query(50, ge=1, le=200),  # entre 1 et 200 messages
    db: Session = Depends(get_db),
):
    if db.get(models.Room, room_id) is None:
        raise HTTPException(status_code=404, detail="Salon introuvable")
    return message_service.get_history(db, room_id, limit)
