"""Empresas (clientes da agência)."""
from sqlalchemy.orm import Session

from app import models
from app.schemas import EmpresaCreate
from app.services import permissoes
from app.services.erros import NaoEncontrado


def listar(db: Session, atual: models.Usuario) -> list[models.Empresa]:
    return db.query(models.Empresa).order_by(models.Empresa.id).all()


def obter(db: Session, atual: models.Usuario, empresa_id: int) -> models.Empresa:
    empresa = db.get(models.Empresa, empresa_id)
    if not empresa:
        raise NaoEncontrado("Empresa não encontrada")
    return empresa


def criar(db: Session, atual: models.Usuario, dados: EmpresaCreate) -> models.Empresa:
    permissoes.exigir_gestor(atual)
    empresa = models.Empresa(**dados.model_dump())
    db.add(empresa)
    db.commit()
    db.refresh(empresa)
    return empresa


def atualizar(db: Session, atual: models.Usuario, empresa_id: int, dados: EmpresaCreate) -> models.Empresa:
    permissoes.exigir_gestor(atual)
    empresa = obter(db, atual, empresa_id)
    for campo, valor in dados.model_dump().items():
        setattr(empresa, campo, valor)
    db.commit()
    db.refresh(empresa)
    return empresa


def remover(db: Session, atual: models.Usuario, empresa_id: int) -> None:
    """Remove a empresa e, em cascata, as vagas, candidaturas e vínculos dela."""
    permissoes.exigir_gestor(atual)
    empresa = obter(db, atual, empresa_id)
    for vaga in db.query(models.Vaga).filter(models.Vaga.empresa_id == empresa_id).all():
        db.query(models.Candidatura).filter(models.Candidatura.vaga_id == vaga.id).delete()
        vaga.beneficios.clear()
        vaga.requisitos.clear()
        db.delete(vaga)
    db.flush()
    db.delete(empresa)
    db.commit()
