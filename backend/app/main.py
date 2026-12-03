import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import engine
from app.migracoes import aplicar_migracoes, trava_de_inicializacao
from app.routers import empresas, vagas, candidatos, candidaturas
from app.routers import auth as auth_router
from app.seeds import rodar_seeds

logging.basicConfig(level=logging.INFO, format="%(levelname)s [%(name)s] %(message)s")


def inicializar_banco() -> None:
    """Migra o banco (Alembic) e roda os seeds, um processo por vez."""
    with trava_de_inicializacao(engine):
        aplicar_migracoes(engine)
        rodar_seeds()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Roda uma vez por processo (cada worker do Gunicorn), antes de aceitar requisições.
    inicializar_banco()
    yield


app = FastAPI(title="Agência de Empregos API", lifespan=lifespan)

_cors_origins_env = os.getenv("CORS_ORIGINS", "")
_allowed_origins = (
    [o.strip() for o in _cors_origins_env.split(",") if o.strip()]
    if _cors_origins_env
    else [
        "https://projeto-integrador-senac.streamlit.app",
        "http://localhost:8501",
    ]
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth_router.router,    prefix="/auth",         tags=["Auth"])
app.include_router(empresas.router,       prefix="/empresas",     tags=["Empresas"])
app.include_router(vagas.router,          prefix="/vagas",        tags=["Vagas"])
app.include_router(candidatos.router,     prefix="/candidatos",   tags=["Candidatos"])
app.include_router(candidaturas.router,   prefix="/candidaturas", tags=["Candidaturas"])


@app.get("/")
def root():
    return {"message": "Agência de Empregos API", "docs": "/docs"}
