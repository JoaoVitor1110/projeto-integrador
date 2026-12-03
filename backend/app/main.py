import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.database import engine
from app.migracoes import aplicar_migracoes, trava_de_inicializacao
from app.routers import empresas, vagas, candidatos, candidaturas, dashboard, chat
from app.routers import auth as auth_router
from app.seeds import rodar_seeds
from app.services.erros import ErroDeNegocio, NaoAutenticado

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
    expose_headers=["Content-Disposition"],  # o frontend lê o nome do currículo baixado
)


@app.exception_handler(ErroDeNegocio)
async def _erro_de_negocio(_request: Request, exc: ErroDeNegocio):
    """Converte os erros da camada de serviços no mesmo formato do HTTPException ({"detail": ...})."""
    headers = {"WWW-Authenticate": "Bearer"} if isinstance(exc, NaoAutenticado) else None
    return JSONResponse(status_code=exc.status_http, content={"detail": exc.mensagem}, headers=headers)

app.include_router(auth_router.router,    prefix="/auth",         tags=["Auth"])
app.include_router(empresas.router,       prefix="/empresas",     tags=["Empresas"])
app.include_router(vagas.router,          prefix="/vagas",        tags=["Vagas"])
app.include_router(candidatos.router,     prefix="/candidatos",   tags=["Candidatos"])
app.include_router(candidaturas.router,   prefix="/candidaturas", tags=["Candidaturas"])
app.include_router(dashboard.router,      prefix="/dashboard",    tags=["Dashboard"])
app.include_router(chat.router,           prefix="/chat",         tags=["Chat"])


@app.get("/")
def root():
    return {"message": "Agência de Empregos API", "docs": "/docs"}
