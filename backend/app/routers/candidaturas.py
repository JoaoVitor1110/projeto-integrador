from typing import List, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import auth, models
from app.database import get_db
from app.models import StatusCandidaturaEnum
from app.schemas import CandidaturaCreate, CandidaturaResponse
from app.services import candidaturas_service

router = APIRouter()
_USUARIO = Depends(auth.get_usuario_atual)


class CandidaturaStatusUpdate(BaseModel):
    status: StatusCandidaturaEnum


@router.post("/", response_model=CandidaturaResponse)
def create_candidatura(candidatura: CandidaturaCreate, db: Session = Depends(get_db),
                       atual: models.Usuario = _USUARIO):
    return candidaturas_service.criar(db, atual, candidatura)


@router.get("/", response_model=List[CandidaturaResponse])
def list_candidaturas(
    vaga_id: Optional[int] = None,
    candidato_id: Optional[int] = None,
    status: Optional[StatusCandidaturaEnum] = None,
    db: Session = Depends(get_db),
    atual: models.Usuario = _USUARIO,
):
    return candidaturas_service.listar(db, atual, vaga_id, candidato_id, status)


@router.get("/{id}", response_model=CandidaturaResponse)
def get_candidatura(id: int, db: Session = Depends(get_db), atual: models.Usuario = _USUARIO):
    return candidaturas_service.obter(db, atual, id)


@router.put("/{id}/status", response_model=CandidaturaResponse)
def update_status(id: int, body: CandidaturaStatusUpdate, db: Session = Depends(get_db),
                  atual: models.Usuario = _USUARIO):
    return candidaturas_service.atualizar_status(db, atual, id, body.status)
