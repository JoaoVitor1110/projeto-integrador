"""Candidatos: cadastro, "meu cadastro" e currículo (com permissões por perfil)."""
import os
import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app import models
from app.schemas import CandidatoCreate
from app.services import permissoes
from app.services.erros import NaoEncontrado, RequisicaoInvalida
from app.storage import Armazenamento, ArquivoNaoEncontrado

TIPOS_CURRICULO = {
    "application/pdf": ".pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
    "application/msword": ".doc",
}
TIPO_POR_EXTENSAO = {ext: tipo for tipo, ext in TIPOS_CURRICULO.items()}
TAMANHO_MAXIMO_CURRICULO = 10 * 1024 * 1024  # 10 MB


@dataclass
class ArquivoBaixado:
    conteudo: bytes
    media_type: str
    nome_arquivo: str


def listar(db: Session, atual: models.Usuario) -> list[models.Candidato]:
    """Admin: todos. Recrutador: inscritos nas vagas dele. Demais: só o próprio cadastro."""
    q = permissoes.filtrar_candidatos(db.query(models.Candidato), atual)
    return q.order_by(models.Candidato.id).all()


def _buscar(db: Session, candidato_id: int) -> models.Candidato:
    candidato = db.get(models.Candidato, candidato_id)
    if not candidato:
        raise NaoEncontrado("Candidato não encontrado")
    return candidato


def obter(db: Session, atual: models.Usuario, candidato_id: int) -> models.Candidato:
    candidato = _buscar(db, candidato_id)
    if not permissoes.pode_ver_candidato(db, atual, candidato):
        raise permissoes.negar(atual)
    return candidato


def obter_meu(db: Session, atual: models.Usuario) -> models.Candidato:
    candidato = permissoes.candidato_do_usuario(db, atual)
    if not candidato:
        raise NaoEncontrado("Você ainda não tem cadastro de candidato")
    return candidato


def _email_de_outro_candidato(db: Session, email: str, exceto_id: int | None = None) -> bool:
    q = db.query(models.Candidato.id).filter(models.Candidato.email == email)
    if exceto_id is not None:
        q = q.filter(models.Candidato.id != exceto_id)
    return q.first() is not None


def _criar_proprio(db: Session, atual: models.Usuario, dados: CandidatoCreate) -> models.Candidato:
    if permissoes.candidato_do_usuario(db, atual):
        raise RequisicaoInvalida("Você já possui cadastro de candidato")
    if _email_de_outro_candidato(db, atual.email):
        raise RequisicaoInvalida(
            "Já existe um candidato com o seu e-mail cadastrado pela agência. Procure a agência para vincular."
        )
    campos = dados.model_dump()
    campos["email"] = atual.email  # o e-mail do cadastro é o da conta (vínculo)
    candidato = models.Candidato(**campos, usuario_id=atual.id)
    db.add(candidato)
    db.commit()
    db.refresh(candidato)
    return candidato


def criar(db: Session, atual: models.Usuario, dados: CandidatoCreate) -> models.Candidato:
    """Admin cadastra qualquer candidato (sem vínculo). Visualizador cria o próprio (vinculado)."""
    if permissoes.eh_admin(atual):
        if _email_de_outro_candidato(db, dados.email):
            raise RequisicaoInvalida("Email já cadastrado")
        candidato = models.Candidato(**dados.model_dump())
        db.add(candidato)
        db.commit()
        db.refresh(candidato)
        return candidato
    if permissoes.eh_recrutador(atual):
        raise permissoes.negar(atual)
    return _criar_proprio(db, atual, dados)


def _aplicar(db: Session, candidato: models.Candidato, atual: models.Usuario, dados: CandidatoCreate):
    campos = dados.model_dump()
    if permissoes.eh_admin(atual) and not permissoes.eh_dono(atual, candidato):
        if _email_de_outro_candidato(db, campos["email"], exceto_id=candidato.id):
            raise RequisicaoInvalida("Email já cadastrado")
    else:
        campos["email"] = candidato.email  # dono não troca o e-mail do vínculo
    for campo, valor in campos.items():
        setattr(candidato, campo, valor)
    db.commit()
    db.refresh(candidato)
    return candidato


def atualizar(db: Session, atual: models.Usuario, candidato_id: int, dados: CandidatoCreate) -> models.Candidato:
    """Admin edita qualquer um; o dono edita o próprio; recrutador só lê."""
    candidato = _buscar(db, candidato_id)
    if not (permissoes.eh_admin(atual) or permissoes.eh_dono(atual, candidato)):
        raise permissoes.negar(atual)
    return _aplicar(db, candidato, atual, dados)


def salvar_meu(db: Session, atual: models.Usuario, dados: CandidatoCreate) -> models.Candidato:
    """PUT /candidatos/me: atualiza o próprio cadastro ou cria se ainda não existir."""
    candidato = permissoes.candidato_do_usuario(db, atual)
    if candidato is None:
        if permissoes.eh_recrutador(atual) or permissoes.eh_admin(atual):
            raise NaoEncontrado("Você ainda não tem cadastro de candidato")
        return _criar_proprio(db, atual, dados)
    return _aplicar(db, candidato, atual, dados)


def remover(db: Session, atual: models.Usuario, candidato_id: int, armazenamento: Armazenamento) -> None:
    permissoes.exigir_admin(atual)
    candidato = _buscar(db, candidato_id)
    db.query(models.Candidatura).filter(models.Candidatura.candidato_id == candidato.id).delete()
    if candidato.curriculo_path:
        armazenamento.remover(candidato.curriculo_path)
    db.delete(candidato)
    db.commit()


def enviar_curriculo(db: Session, atual: models.Usuario, candidato_id: int, conteudo: bytes,
                     content_type: str | None, armazenamento: Armazenamento) -> models.Candidato:
    """Admin ou o dono do cadastro enviam (substituindo o anterior)."""
    candidato = _buscar(db, candidato_id)
    if not (permissoes.eh_admin(atual) or permissoes.eh_dono(atual, candidato)):
        raise permissoes.negar(atual)
    if content_type not in TIPOS_CURRICULO:
        raise RequisicaoInvalida("Formato inválido. Envie um arquivo PDF ou DOCX.")
    if len(conteudo) > TAMANHO_MAXIMO_CURRICULO:
        raise RequisicaoInvalida("Arquivo muito grande. O limite é 10 MB.")
    if not conteudo:
        raise RequisicaoInvalida("Arquivo vazio.")
    nome = f"candidato_{candidato.id}_{uuid.uuid4().hex[:8]}{TIPOS_CURRICULO[content_type]}"
    nome = armazenamento.salvar(nome, conteudo, content_type)
    anterior = candidato.curriculo_path
    candidato.curriculo_path = nome
    db.commit()
    db.refresh(candidato)
    if anterior and anterior != nome:
        armazenamento.remover(anterior)
    return candidato


def baixar_curriculo(db: Session, atual: models.Usuario, candidato_id: int,
                     armazenamento: Armazenamento) -> ArquivoBaixado:
    candidato = obter(db, atual, candidato_id)
    if not candidato.curriculo_path:
        raise NaoEncontrado("Currículo não encontrado")
    try:
        conteudo = armazenamento.baixar(candidato.curriculo_path)
    except ArquivoNaoEncontrado:
        raise NaoEncontrado("Currículo não encontrado")
    ext = os.path.splitext(candidato.curriculo_path)[1].lower()
    media_type = TIPO_POR_EXTENSAO.get(ext, "application/octet-stream")
    return ArquivoBaixado(conteudo, media_type, f"curriculo_{candidato.nome.replace(' ', '_')}{ext}")
