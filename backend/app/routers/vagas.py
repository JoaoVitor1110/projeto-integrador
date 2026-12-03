from typing import List, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import auth, models
from app.database import get_db
from app.models import ModalidadeEnum, StatusVagaEnum, TipoContratoEnum
from app.schemas import VagaCreate, VagaResponse
from app.services import vagas_service
from app.services.vagas_service import FiltrosVaga

router = APIRouter()
_USUARIO = Depends(auth.get_usuario_atual)


class AtribuirRecrutadorBody(BaseModel):
    recrutador_id: Optional[int] = None


@router.post("/", response_model=VagaResponse)
def create_vaga(vaga: VagaCreate, db: Session = Depends(get_db), atual: models.Usuario = _USUARIO):
    return vagas_service.criar(db, atual, vaga)


@router.get("/", response_model=List[VagaResponse])
def list_vagas(
    modalidade: Optional[ModalidadeEnum] = None,
    tipo_contrato: Optional[TipoContratoEnum] = None,
    vaga_pcd: Optional[bool] = None,
    status: Optional[StatusVagaEnum] = None,
    recrutador_id: Optional[int] = None,
    empresa_id: Optional[int] = None,
    db: Session = Depends(get_db),
    atual: models.Usuario = _USUARIO,
):
    filtros = FiltrosVaga(modalidade, tipo_contrato, vaga_pcd, status, recrutador_id, empresa_id)
    return vagas_service.listar(db, atual, filtros)


@router.get("/{id}", response_model=VagaResponse)
def get_vaga(id: int, db: Session = Depends(get_db), atual: models.Usuario = _USUARIO):
    return vagas_service.obter(db, atual, id)


@router.put("/{id}", response_model=VagaResponse)
def update_vaga(id: int, vaga: VagaCreate, db: Session = Depends(get_db), atual: models.Usuario = _USUARIO):
    return vagas_service.atualizar(db, atual, id, vaga)


@router.patch("/{id}/recrutador", response_model=VagaResponse)
def atribuir_recrutador(id: int, body: AtribuirRecrutadorBody, db: Session = Depends(get_db),
                        atual: models.Usuario = _USUARIO):
    return vagas_service.atribuir_recrutador(db, atual, id, body.recrutador_id)


@router.delete("/{id}", status_code=204)
def delete_vaga(id: int, db: Session = Depends(get_db), atual: models.Usuario = _USUARIO):
    vagas_service.remover(db, atual, id)
