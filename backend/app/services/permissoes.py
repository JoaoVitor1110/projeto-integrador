"""Regras de visibilidade por perfil (LGPD — design, seção 6, item 9).

- admin: vê e gerencia tudo;
- recrutador: vê os candidatos e as candidaturas **das vagas dele**
  (``vagas.recrutador_id``); muda status só nessas candidaturas;
- dono do cadastro (normalmente o visualizador/candidato): vê e edita só o
  próprio candidato (``candidatos.usuario_id``), currículo e candidaturas.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.models import PerfilEnum
from app.services.erros import SemPermissao


def eh_admin(usuario: models.Usuario) -> bool:
    return usuario.perfil == PerfilEnum.admin


def eh_recrutador(usuario: models.Usuario) -> bool:
    return usuario.perfil == PerfilEnum.recrutador


def eh_gestor(usuario: models.Usuario) -> bool:
    """Admin ou recrutador (equipe da agência)."""
    return usuario.perfil in (PerfilEnum.admin, PerfilEnum.recrutador)


def negar(usuario: models.Usuario) -> SemPermissao:
    perfil = getattr(usuario.perfil, "value", usuario.perfil)
    return SemPermissao(f"Perfil '{perfil}' não tem permissão para esta ação.")


def exigir_admin(usuario: models.Usuario) -> None:
    if not eh_admin(usuario):
        raise negar(usuario)


def exigir_gestor(usuario: models.Usuario) -> None:
    if not eh_gestor(usuario):
        raise negar(usuario)


def candidato_do_usuario(db: Session, usuario: models.Usuario) -> models.Candidato | None:
    return db.query(models.Candidato).filter(models.Candidato.usuario_id == usuario.id).first()


def vagas_do_recrutador(usuario: models.Usuario):
    """Subconsulta com os ids das vagas sob responsabilidade do usuário."""
    return select(models.Vaga.id).where(models.Vaga.recrutador_id == usuario.id)


def eh_dono(usuario: models.Usuario, candidato: models.Candidato) -> bool:
    return candidato.usuario_id is not None and candidato.usuario_id == usuario.id


def filtrar_candidatos(query, usuario: models.Usuario):
    if eh_admin(usuario):
        return query
    if eh_recrutador(usuario):
        inscritos = select(models.Candidatura.candidato_id).where(
            models.Candidatura.vaga_id.in_(vagas_do_recrutador(usuario))
        )
        return query.filter(
            (models.Candidato.id.in_(inscritos)) | (models.Candidato.usuario_id == usuario.id)
        )
    return query.filter(models.Candidato.usuario_id == usuario.id)


def filtrar_candidaturas(query, usuario: models.Usuario):
    if eh_admin(usuario):
        return query
    meus_candidatos = select(models.Candidato.id).where(models.Candidato.usuario_id == usuario.id)
    if eh_recrutador(usuario):
        return query.filter(
            models.Candidatura.vaga_id.in_(vagas_do_recrutador(usuario))
            | models.Candidatura.candidato_id.in_(meus_candidatos)
        )
    return query.filter(models.Candidatura.candidato_id.in_(meus_candidatos))


def pode_ver_candidato(db: Session, usuario: models.Usuario, candidato: models.Candidato) -> bool:
    if eh_admin(usuario) or eh_dono(usuario, candidato):
        return True
    if eh_recrutador(usuario):
        return db.query(models.Candidatura.id).filter(
            models.Candidatura.candidato_id == candidato.id,
            models.Candidatura.vaga_id.in_(vagas_do_recrutador(usuario)),
        ).first() is not None
    return False


def gerencia_vaga(usuario: models.Usuario, vaga: models.Vaga) -> bool:
    """Pode cuidar das candidaturas desta vaga (admin ou recrutador responsável)."""
    return eh_admin(usuario) or (eh_recrutador(usuario) and vaga.recrutador_id == usuario.id)


def pode_ver_candidatura(usuario: models.Usuario, candidatura: models.Candidatura) -> bool:
    return (
        eh_admin(usuario)
        or gerencia_vaga(usuario, candidatura.vaga)
        or eh_dono(usuario, candidatura.candidato)
    )
