"""
Route WebSocket du chat temps réel :   ws://serveur/ws/{id_salon}?token=<JWT>

Un WebSocket est une connexion qui reste OUVERTE : client et serveur peuvent
s'envoyer des messages à tout moment (contrairement à HTTP : une requête = une réponse).

PROTOCOLE (tout est échangé en JSON) :

  Client -> Serveur
    {"type": "message", "content": "Bonjour"}   envoyer un message
    {"type": "typing"}                          "je suis en train d'écrire"

  Serveur -> Clients
    {"type": "message", "id":.., "username":.., "content":.., "created_at":.., "room_id":..}
    {"type": "typing", "username": "alice"}
    {"type": "presence", "users": ["alice", "bob"]}   liste des connectés
    {"type": "error", "detail": "..."}                erreur (envoyée à l'expéditeur seul)

AUTHENTIFICATION : le navigateur ne permet pas d'ajouter un en-tête HTTP à un
WebSocket. Le jeton est donc passé en paramètre d'URL (?token=...).
"""

import json

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect, status

from app import models
from app.database import SessionLocal
from app.dependencies import get_user_from_token
from app.services import message_service
from app.services.connection_manager import manager

router = APIRouter()


@router.websocket("/ws/{room_id}")
async def websocket_endpoint(
    websocket: WebSocket, room_id: int, token: str = Query(...)
):
    # ---------- 1. AUTHENTIFICATION (avant d'accepter la connexion) ----------
    # Session courte : on la ferme tout de suite, on ne garde que des valeurs simples.
    with SessionLocal() as db:
        user = get_user_from_token(token, db)
        room = db.get(models.Room, room_id)
        if user is None or room is None:
            # Code 1008 = "violation de politique" : accès refusé
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        user_id, username = user.id, user.username

    # ---------- 2. CONNEXION AU SALON ----------
    await manager.connect(room_id, websocket, username)
    await manager.broadcast(
        room_id, {"type": "presence", "users": manager.online_users(room_id)}
    )

    try:
        # ---------- 3. BOUCLE DE RÉCEPTION ----------
        while True:
            texte_brut = await websocket.receive_text()

            # On ne fait jamais confiance au client : on vérifie que c'est du JSON valide
            try:
                donnees = json.loads(texte_brut)
            except json.JSONDecodeError:
                continue
            if not isinstance(donnees, dict):
                continue

            type_message = donnees.get("type")

            if type_message == "typing":
                # On prévient les AUTRES (pas l'expéditeur)
                await manager.broadcast(
                    room_id, {"type": "typing", "username": username}, exclude=websocket
                )

            elif type_message == "message":
                contenu = str(donnees.get("content", "")).strip()
                if not contenu:
                    continue
                if len(contenu) > message_service.MAX_MESSAGE_LENGTH:
                    await websocket.send_json(
                        {
                            "type": "error",
                            "detail": "Message trop long (1000 caractères maximum)",
                        }
                    )
                    continue

                # Sauvegarde en base (accès synchrone, suffisant pour ce projet)
                with SessionLocal() as db:
                    message = message_service.create_message(
                        db, user_id, room_id, contenu
                    )
                    sortie = message_service.to_schema(message).model_dump(mode="json")

                # Diffusion à tout le salon, expéditeur compris
                await manager.broadcast(room_id, {"type": "message", **sortie})

    except WebSocketDisconnect:
        pass  # déconnexion normale (onglet fermé, réseau coupé...)
    finally:
        # ---------- 4. NETTOYAGE ----------
        manager.disconnect(room_id, websocket)
        await manager.broadcast(
            room_id, {"type": "presence", "users": manager.online_users(room_id)}
        )
