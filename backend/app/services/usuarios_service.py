"""Contas de acesso: registro, login e gestão de usuários."""
import logging

from sqlalchemy.orm import Session

from app import models
from app.auth import hash_senha, verificar_senha
from app.models import PerfilEnum
from app.services import permissoes
from app.services.erros import NaoAutenticado, NaoEncontrado, RequisicaoInvalida

log = logging.getLogger(__name__)


def _email_em_uso(db: Session, email: str) -> bool:
    return db.query(models.Usuario.id).filter(models.Usuario.email == email).first() is not None


def registrar(db: Session, nome: str, email: str, senha: str) -> models.Usuario:
    """Auto-cadastro: cria conta de visualizador e o cadastro de candidato já vinculado.

    Se já existir um candidato com esse e-mail (cadastrado pelo admin), ele NÃO é
    vinculado: não há verificação de e-mail, e vincular entregaria dados pessoais
    de outra pessoa a quem souber o endereço (LGPD). O admin resolve depois.
    """
    if _email_em_uso(db, email):
        raise RequisicaoInvalida("Email já cadastrado")
    usuario = models.Usuario(
        nome=nome, email=email, senha_hash=hash_senha(senha), perfil=PerfilEnum.visualizador,
    )
    db.add(usuario)
    db.flush()
    existente = db.query(models.Candidato).filter(models.Candidato.email == email).first()
    if existente is None:
        db.add(models.Candidato(nome=nome, email=email, usuario_id=usuario.id))
    else:
        log.warning("Registro de %s: já existe candidato com este e-mail (id=%s); não vinculado",
                    usuario.id, existente.id)
    db.commit()
    db.refresh(usuario)
    return usuario


def autenticar(db: Session, email: str, senha: str) -> models.Usuario:
    usuario = db.query(models.Usuario).filter(models.Usuario.email == email).first()
    if not usuario or not verificar_senha(senha, usuario.senha_hash):
        raise NaoAutenticado("Email ou senha incorretos")
    return usuario


def criar(db: Session, atual: models.Usuario, nome: str, email: str, senha: str,
          perfil: PerfilEnum) -> models.Usuario:
    permissoes.exigir_admin(atual)
    if _email_em_uso(db, email):
        raise RequisicaoInvalida("Email já cadastrado")
    usuario = models.Usuario(nome=nome, email=email, senha_hash=hash_senha(senha), perfil=perfil)
    db.add(usuario)
    db.commit()
    db.refresh(usuario)
    return usuario


def listar(db: Session, atual: models.Usuario) -> list[models.Usuario]:
    permissoes.exigir_admin(atual)
    return db.query(models.Usuario).order_by(models.Usuario.id).all()


def listar_recrutadores(db: Session, atual: models.Usuario) -> list[models.Usuario]:
    """Admins e recrutadores (para selecionar o responsável por uma vaga)."""
    return db.query(models.Usuario).filter(
        models.Usuario.perfil.in_([PerfilEnum.admin, PerfilEnum.recrutador])
    ).order_by(models.Usuario.nome).all()


def remover(db: Session, atual: models.Usuario, usuario_id: int) -> None:
    permissoes.exigir_admin(atual)
    if atual.id == usuario_id:
        raise RequisicaoInvalida("Você não pode excluir seu próprio usuário.")
    alvo = db.get(models.Usuario, usuario_id)
    if not alvo:
        raise NaoEncontrado("Usuário não encontrado.")
    if alvo.perfil == PerfilEnum.admin:
        total_admins = db.query(models.Usuario).filter(models.Usuario.perfil == PerfilEnum.admin).count()
        if total_admins <= 1:
            raise RequisicaoInvalida("Não é possível excluir o último admin do sistema.")
    # Solta as referências antes de apagar (no Postgres a FK é verificada)
    db.query(models.Vaga).filter(models.Vaga.recrutador_id == usuario_id).update(
        {models.Vaga.recrutador_id: None}, synchronize_session=False)
    db.query(models.Candidato).filter(models.Candidato.usuario_id == usuario_id).update(
        {models.Candidato.usuario_id: None}, synchronize_session=False)
    db.delete(alvo)
    db.commit()
