from datetime import timedelta

from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from pydantic import BaseModel, ConfigDict

from app.database import get_db
from app import models, auth
from app.services import usuarios_service

router = APIRouter()


class UsuarioCreate(BaseModel):
    nome: str
    email: str
    senha: str
    perfil: models.PerfilEnum = models.PerfilEnum.visualizador


class UsuarioResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    nome: str
    email: str
    perfil: models.PerfilEnum


class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    usuario: UsuarioResponse


def _token(usuario: models.Usuario) -> dict:
    token = auth.criar_token(
        {"sub": usuario.email},
        timedelta(minutes=auth.ACCESS_TOKEN_EXPIRE_MINUTES),
    )
    return {"access_token": token, "token_type": "bearer", "usuario": usuario}


@router.post("/registro", response_model=TokenResponse)
def registro(dados: UsuarioCreate, db: Session = Depends(get_db)):
    """Auto-cadastro: sempre perfil visualizador, com cadastro de candidato vinculado."""
    return _token(usuarios_service.registrar(db, dados.nome, dados.email, dados.senha))


@router.post("/login", response_model=TokenResponse)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    return _token(usuarios_service.autenticar(db, form.username, form.password))


@router.post("/usuarios", response_model=UsuarioResponse)
def criar_usuario(
    dados: UsuarioCreate,
    db: Session = Depends(get_db),
    atual: models.Usuario = Depends(auth.get_usuario_atual),
):
    return usuarios_service.criar(db, atual, dados.nome, dados.email, dados.senha, dados.perfil)


@router.get("/me", response_model=UsuarioResponse)
def me(usuario: models.Usuario = Depends(auth.get_usuario_atual)):
    return usuario


@router.get("/usuarios", response_model=list[UsuarioResponse])
def listar_usuarios(db: Session = Depends(get_db), atual: models.Usuario = Depends(auth.get_usuario_atual)):
    return usuarios_service.listar(db, atual)


@router.get("/recrutadores", response_model=list[UsuarioResponse])
def listar_recrutadores(db: Session = Depends(get_db), atual: models.Usuario = Depends(auth.get_usuario_atual)):
    """Lista usuários com perfil admin ou recrutador (acessível a qualquer usuário autenticado)."""
    return usuarios_service.listar_recrutadores(db, atual)


@router.delete("/usuarios/{usuario_id}", status_code=204)
def deletar_usuario(
    usuario_id: int,
    db: Session = Depends(get_db),
    atual: models.Usuario = Depends(auth.get_usuario_atual),
):
    usuarios_service.remover(db, atual, usuario_id)
