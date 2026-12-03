from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import auth, models
from app.database import get_db
from app.models import ModalidadeEnum, StatusVagaEnum
from app.schemas import DashboardResumo
from app.services import dashboard_service

router = APIRouter()


@router.get("/resumo", response_model=DashboardResumo)
def resumo(
    recrutador_id: Optional[int] = None,
    status: Optional[StatusVagaEnum] = None,
    modalidade: Optional[ModalidadeEnum] = None,
    empresa_id: Optional[int] = None,
    db: Session = Depends(get_db),
    atual: models.Usuario = Depends(auth.get_usuario_atual),
):
    """KPIs e agregados do dashboard (admin e recrutador; recrutador vê só as vagas dele)."""
    return dashboard_service.resumo(db, atual, recrutador_id, status, modalidade, empresa_id)
