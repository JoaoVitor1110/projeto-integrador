"""Vagas: listagem com filtros, CRUD e atribuição de recrutador."""
from dataclasses import dataclass
from datetime import date
from typing import Optional

from sqlalchemy.orm import Session, selectinload

from app import models
from app.models import ModalidadeEnum, PerfilEnum, StatusVagaEnum, TipoContratoEnum
from app.schemas import VagaCreate
from app.services import permissoes
from app.services.erros import NaoEncontrado, RequisicaoInvalida

# Carrega junto o que o VagaResponse serializa (evita uma consulta por vaga)
CARREGAR_VAGA = (
    selectinload(models.Vaga.empresa),
    selectinload(models.Vaga.recrutador),
    selectinload(models.Vaga.beneficios),
    selectinload(models.Vaga.requisitos),
)


@dataclass
class FiltrosVaga:
    modalidade: Optional[ModalidadeEnum] = None
    tipo_contrato: Optional[TipoContratoEnum] = None
    vaga_pcd: Optional[bool] = None
    status: Optional[StatusVagaEnum] = None
    recrutador_id: Optional[int] = None
    empresa_id: Optional[int] = None


def consulta(db: Session, filtros: FiltrosVaga | None = None):
    """Query de vagas com filtros (todas as vagas são visíveis a qualquer usuário logado)."""
    f = filtros or FiltrosVaga()
    q = db.query(models.Vaga).options(*CARREGAR_VAGA)
    if f.modalidade:
        q = q.filter(models.Vaga.modalidade == f.modalidade)
    if f.tipo_contrato:
        q = q.filter(models.Vaga.tipo_contrato == f.tipo_contrato)
    if f.vaga_pcd is not None:
        q = q.filter(models.Vaga.vaga_pcd == f.vaga_pcd)
    if f.status:
        q = q.filter(models.Vaga.status == f.status)
    if f.recrutador_id is not None:
        q = q.filter(models.Vaga.recrutador_id == f.recrutador_id)
    if f.empresa_id is not None:
        q = q.filter(models.Vaga.empresa_id == f.empresa_id)
    return q.order_by(models.Vaga.id)


def listar(db: Session, atual: models.Usuario, filtros: FiltrosVaga | None = None) -> list[models.Vaga]:
    return consulta(db, filtros).all()


def obter(db: Session, atual: models.Usuario, vaga_id: int) -> models.Vaga:
    vaga = db.get(models.Vaga, vaga_id)
    if not vaga:
        raise NaoEncontrado("Vaga não encontrada")
    return vaga


def _validar_empresa(db: Session, empresa_id: int) -> None:
    if db.get(models.Empresa, empresa_id) is None:
        raise NaoEncontrado("Empresa não encontrada")


def _validar_recrutador(db: Session, recrutador_id: Optional[int]) -> None:
    if recrutador_id is None:
        return
    recrutador = db.get(models.Usuario, recrutador_id)
    if not recrutador:
        raise NaoEncontrado("Usuário não encontrado")
    if recrutador.perfil not in (PerfilEnum.admin, PerfilEnum.recrutador):
        raise RequisicaoInvalida("Usuário não tem perfil de recrutador")


def _definir_beneficios(db: Session, vaga: models.Vaga, nomes: list[str]) -> None:
    vaga.beneficios.clear()
    for nome in nomes:
        nome = (nome or "").strip()
        if not nome:
            continue
        beneficio = db.query(models.Beneficio).filter(models.Beneficio.nome == nome).first()
        if not beneficio:
            beneficio = models.Beneficio(nome=nome)
            db.add(beneficio)
            db.flush()
        if beneficio not in vaga.beneficios:
            vaga.beneficios.append(beneficio)


def _definir_requisitos(db: Session, vaga: models.Vaga, lista: list[dict]) -> None:
    vaga.requisitos.clear()
    for item in lista:
        descricao = (item.get("descricao") or "").strip()
        if not descricao:
            continue
        nivel = item.get("nivel") or "desejavel"
        if nivel not in models.NivelRequisitoEnum.__members__:
            raise RequisicaoInvalida(f"Nível de requisito inválido: {nivel}")
        requisito = models.Requisito(descricao=descricao, nivel=nivel)
        db.add(requisito)
        vaga.requisitos.append(requisito)


def criar(db: Session, atual: models.Usuario, dados: VagaCreate) -> models.Vaga:
    permissoes.exigir_gestor(atual)
    campos = dados.model_dump()
    beneficios = campos.pop("beneficios_nomes", [])
    requisitos = campos.pop("requisitos_lista", [])
    _validar_empresa(db, campos["empresa_id"])
    _validar_recrutador(db, campos.get("recrutador_id"))
    hoje = date.today()
    campos["data_publicacao"] = campos.get("data_publicacao") or hoje
    campos["data_abertura"] = campos.get("data_abertura") or hoje
    vaga = models.Vaga(**campos)
    db.add(vaga)
    db.flush()
    _definir_beneficios(db, vaga, beneficios)
    _definir_requisitos(db, vaga, requisitos)
    db.commit()
    db.refresh(vaga)
    return vaga


def atualizar(db: Session, atual: models.Usuario, vaga_id: int, dados: VagaCreate) -> models.Vaga:
    """Atualiza os campos **enviados** na requisição.

    Campos ausentes no JSON ficam como estão (na v1 eram zerados — ex.: o
    recrutador sumia ao editar pelo Streamlit). ``beneficios_nomes`` e
    ``requisitos_lista``, quando enviados, substituem as listas da vaga.
    """
    permissoes.exigir_gestor(atual)
    vaga = obter(db, atual, vaga_id)
    campos = dados.model_dump(exclude_unset=True)
    beneficios = campos.pop("beneficios_nomes", None)
    requisitos = campos.pop("requisitos_lista", None)
    if "empresa_id" in campos:
        _validar_empresa(db, campos["empresa_id"])
    if "recrutador_id" in campos:
        _validar_recrutador(db, campos["recrutador_id"])
    if campos.get("status") == StatusVagaEnum.encerrada and vaga.status != StatusVagaEnum.encerrada:
        if not campos.get("data_fechamento"):
            campos["data_fechamento"] = date.today()
    for campo, valor in campos.items():
        setattr(vaga, campo, valor)
    if beneficios is not None:
        _definir_beneficios(db, vaga, beneficios)
    if requisitos is not None:
        _definir_requisitos(db, vaga, requisitos)
    db.commit()
    db.refresh(vaga)
    return vaga


def atribuir_recrutador(db: Session, atual: models.Usuario, vaga_id: int,
                        recrutador_id: Optional[int]) -> models.Vaga:
    permissoes.exigir_gestor(atual)
    vaga = obter(db, atual, vaga_id)
    _validar_recrutador(db, recrutador_id)
    vaga.recrutador_id = recrutador_id
    db.commit()
    db.refresh(vaga)
    return vaga


def remover(db: Session, atual: models.Usuario, vaga_id: int) -> None:
    permissoes.exigir_gestor(atual)
    vaga = obter(db, atual, vaga_id)
    # candidaturas têm vaga_id NOT NULL: precisam sair antes (na v1 isso dava erro 500)
    db.query(models.Candidatura).filter(models.Candidatura.vaga_id == vaga.id).delete()
    vaga.beneficios.clear()
    vaga.requisitos.clear()
    db.delete(vaga)
    db.commit()
