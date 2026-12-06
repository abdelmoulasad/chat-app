"""
Point d'entrée de l'application FastAPI.
Lancement :  uvicorn app.main:app --reload
"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import models
from app.database import Base, SessionLocal, engine
from app.routers import auth, rooms, websocket

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Code exécuté au démarrage du serveur."""
    # Crée les tables si elles n'existent pas encore
    Base.metadata.create_all(bind=engine)

    # Crée un salon par défaut pour que le chat ne soit jamais vide
    with SessionLocal() as db:
        if db.query(models.Room).count() == 0:
            db.add(models.Room(name="Général"))
            db.commit()
    yield


app = FastAPI(title="Chat temps réel", version="1.0.0", lifespan=lifespan)


@app.middleware("http")
async def en_tetes_de_securite(request: Request, call_next):
    """
    Ajoute des en-têtes de sécurité à chaque réponse.
    La Content-Security-Policy (CSP) est une 2e protection contre le XSS :
    le navigateur refuse d'exécuter tout script qui ne vient pas de notre site.
    (On l'exclut pour /docs, car Swagger charge ses scripts depuis un CDN.)
    """
    reponse = await call_next(request)
    if not request.url.path.startswith(("/docs", "/redoc", "/openapi.json")):
        reponse.headers["Content-Security-Policy"] = (
            "default-src 'self'; connect-src 'self' ws: wss:; img-src 'self' data:"
        )
    reponse.headers["X-Content-Type-Options"] = "nosniff"
    reponse.headers["X-Frame-Options"] = "DENY"
    return reponse


# Routes de l'API et du WebSocket
app.include_router(auth.router)
app.include_router(rooms.router)
app.include_router(websocket.router)

# Fichiers du frontend (CSS, JS) servis sous /static
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def page_connexion():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/chat", include_in_schema=False)
def page_chat():
    return FileResponse(STATIC_DIR / "chat.html")


@app.get("/health", tags=["Santé"])
def health():
    """Utilisé par Render pour vérifier que l'application est vivante."""
    return {"status": "ok"}
