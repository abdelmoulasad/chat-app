"""
Gestionnaire de connexions WebSocket.

Il garde en MÉMOIRE la liste des connexions ouvertes, salon par salon :

    { id_salon: { websocket1: "alice", websocket2: "bob", ... } }

Il permet de :
  - diffuser un message à tous les membres d'un salon (broadcast)
  - connaître la liste des utilisateurs connectés d'un salon

Limite : tout est en mémoire d'UN SEUL processus. Avec plusieurs serveurs il
faudrait un "bus" partagé (ex. Redis pub/sub).
"""

from fastapi import WebSocket


class ConnectionManager:
    def __init__(self) -> None:
        self.rooms: dict[int, dict[WebSocket, str]] = {}

    async def connect(self, room_id: int, websocket: WebSocket, username: str) -> None:
        """Accepte la connexion WebSocket et l'enregistre dans le salon."""
        await websocket.accept()
        self.rooms.setdefault(room_id, {})[websocket] = username

    def disconnect(self, room_id: int, websocket: WebSocket) -> None:
        """Retire la connexion du salon (et supprime le salon s'il est vide)."""
        connexions = self.rooms.get(room_id)
        if connexions is None:
            return
        connexions.pop(websocket, None)
        if not connexions:
            del self.rooms[room_id]

    def online_users(self, room_id: int) -> list[str]:
        """Liste triée des utilisateurs connectés (sans doublon si plusieurs onglets)."""
        return sorted(set(self.rooms.get(room_id, {}).values()))

    async def broadcast(
        self, room_id: int, payload: dict, exclude: WebSocket | None = None
    ) -> None:
        """Envoie `payload` (converti en JSON) à tous les membres du salon."""
        for websocket in list(
            self.rooms.get(room_id, {})
        ):  # list() : copie de sécurité
            if websocket is exclude:
                continue
            try:
                await websocket.send_json(payload)
            except Exception:
                # Connexion cassée : on la retire pour ne pas réessayer
                self.disconnect(room_id, websocket)


# Instance unique partagée par toute l'application
manager = ConnectionManager()
