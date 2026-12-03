"""Candidaturas: inscrição em vagas e acompanhamento de status."""
from datetime import date
from typing import Optional

from sqlalchemy.orm import Session, selectinload

from app import models
from app.models import StatusCandidaturaEnum, StatusVagaEnum
from app.schemas import CandidaturaCreate
from app.services import permissoes
from app.services.erros import NaoEncontrado, RequisicaoInvalida
from app.services.vagas_service import CARREGAR_VAGA

CARREGAR_CANDIDATURA = (
    selectinload(models.Candidatura.candidato),
    selectinload(models.Candidatura.vaga).options(*CARREGAR_VAGA),
)


def consulta(db: Session, atual: models.Usuario, vaga_id: Optional[int] = None,
             candidato_id: Optional[int] = None, status: Optional[StatusCandidaturaEnum] = None):
    """Candidaturas visíveis ao usuário (admin: todas; recrutador: das vagas dele; candidato: as próprias)."""
    q = permissoes.filtrar_candidaturas(db.query(models.Candidatura), atual).options(*CARREGAR_CANDIDATURA)
    if vaga_id is not None:
        q = q.filter(models.Candidatura.vaga_id == vaga_id)
    if candidato_id is not None:
        q = q.filter(models.Candidatura.candidato_id == candidato_id)
    if status is not None:
        q = q.filter(models.Candidatura.status == status)
    return q.order_by(models.Candidatura.id)


def listar(db: Session, atual: models.Usuario, vaga_id: Optional[int] = None,
           candidato_id: Optional[int] = None, status: Optional[StatusCandidaturaEnum] = None):
    return consulta(db, atual, vaga_id, candidato_id, status).all()


def _buscar(db: Session, candidatura_id: int) -> models.Candidatura:
    candidatura = db.get(models.Candidatura, candidatura_id)
    if not candidatura:
        raise NaoEncontrado("Candidatura não encontrada")
    return candidatura


def obter(db: Session, atual: models.Usuario, candidatura_id: int) -> models.Candidatura:
    candidatura = _buscar(db, candidatura_id)
    if not permissoes.pode_ver_candidatura(atual, candidatura):
        raise permissoes.negar(atual)
    return candidatura


def criar(db: Session, atual: models.Usuario, dados: CandidaturaCreate) -> models.Candidatura:
    """Admin inscreve qualquer candidato; recrutador, em vagas dele; o candidato, só a si mesmo."""
    vaga = db.get(models.Vaga, dados.vaga_id)
    if not vaga:
        raise NaoEncontrado("Vaga não encontrada")
    candidato = db.get(models.Candidato, dados.candidato_id)
    if not candidato:
        raise NaoEncontrado("Candidato não encontrado")

    gestor_da_vaga = permissoes.gerencia_vaga(atual, vaga)
    if not gestor_da_vaga and not permissoes.eh_dono(atual, candidato):
        raise permissoes.negar(atual)

    campos = dados.model_dump()
    if not gestor_da_vaga:
        # o próprio candidato: sempre começa pendente, com a data de hoje, e só em vaga aberta
        if vaga.status != StatusVagaEnum.aberta:
            raise RequisicaoInvalida("Esta vaga está encerrada")
        campos["status"] = StatusCandidaturaEnum.pendente
        campos["data_candidatura"] = None
    campos["data_candidatura"] = campos.get("data_candidatura") or date.today()

    ja_existe = db.query(models.Candidatura.id).filter(
        models.Candidatura.vaga_id == vaga.id, models.Candidatura.candidato_id == candidato.id,
    ).first()
    if ja_existe:
        raise RequisicaoInvalida("Candidato já inscrito nesta vaga")

    candidatura = models.Candidatura(**campos)
    db.add(candidatura)
    db.commit()
    db.refresh(candidatura)
    return candidatura


def atualizar_status(db: Session, atual: models.Usuario, candidatura_id: int,
                     status: StatusCandidaturaEnum) -> models.Candidatura:
    """Admin, ou o recrutador responsável pela vaga."""
    candidatura = _buscar(db, candidatura_id)
    if not permissoes.gerencia_vaga(atual, candidatura.vaga):
        raise permissoes.negar(atual)
    candidatura.status = status
    db.commit()
    db.refresh(candidatura)
    return candidatura
