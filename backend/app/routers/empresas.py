from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import auth, models
from app.database import get_db
from app.schemas import EmpresaCreate, EmpresaResponse
from app.services import empresas_service

router = APIRouter()
_USUARIO = Depends(auth.get_usuario_atual)


@router.post("/", response_model=EmpresaResponse)
def create_empresa(empresa: EmpresaCreate, db: Session = Depends(get_db), atual: models.Usuario = _USUARIO):
    return empresas_service.criar(db, atual, empresa)


@router.get("/", response_model=List[EmpresaResponse])
def list_empresas(db: Session = Depends(get_db), atual: models.Usuario = _USUARIO):
    return empresas_service.listar(db, atual)


@router.get("/{id}", response_model=EmpresaResponse)
def get_empresa(id: int, db: Session = Depends(get_db), atual: models.Usuario = _USUARIO):
    return empresas_service.obter(db, atual, id)


@router.put("/{id}", response_model=EmpresaResponse)
def update_empresa(id: int, empresa: EmpresaCreate, db: Session = Depends(get_db),
                   atual: models.Usuario = _USUARIO):
    return empresas_service.atualizar(db, atual, id, empresa)


@router.delete("/{id}", status_code=204)
def delete_empresa(id: int, db: Session = Depends(get_db), atual: models.Usuario = _USUARIO):
    empresas_service.remover(db, atual, id)
