import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
import os

from app.database import engine, Base
from app.routers import tournaments, anfitriones, equipos, jugadores, jornadas, partidos, partido_arbitraje, partido_sets, asistencias, usuarios, auth, auditoria, uploads, torneo_contenido
from app.scheduler import start_scheduler, stop_scheduler

# Logging: nivel INFO para ver el arranque del scheduler y los envíos de WhatsApp.
# Los logs salen por stdout, visibles con `docker logs vsportmanager-api`.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)

# Rate limiter
limiter = Limiter(key_func=get_remote_address)

# Crear las tablas en la BD al iniciar (si no existen)
# Base.metadata.create_all(bind=engine)

# Crear carpeta de uploads si no existe
os.makedirs("uploads", exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: arrancar el scheduler de recordatorios por WhatsApp
    start_scheduler()
    yield
    # Shutdown: detener el scheduler limpiamente
    stop_scheduler()


app = FastAPI(title="Torneos API", version="0.1.0", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS — permite que tu front local consuma la API sin problemas
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "https://tornealo-sports.com",
        "https://www.tornealo-sports.com",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Registrar routers
app.include_router(anfitriones.router)
app.include_router(tournaments.router)
app.include_router(equipos.router)
app.include_router(jugadores.router)
app.include_router(jornadas.router)
app.include_router(partidos.router)
app.include_router(partido_arbitraje.router)
app.include_router(partido_sets.router)
app.include_router(asistencias.router)
app.include_router(usuarios.router)
app.include_router(auth.router)
app.include_router(auditoria.router)
app.include_router(torneo_contenido.router)
# POST /uploads/imagen y redirects publicos /{carpeta}/{nombre}: deben ir antes del mount /uploads
app.include_router(uploads.router)
app.include_router(uploads.public_router)

# Servir archivos estáticos (fotos)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")