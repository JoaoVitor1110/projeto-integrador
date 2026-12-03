"""habilita a extensão pgvector (apenas PostgreSQL)

Revision ID: e9a3c4d5f6b7
Revises: d8f2b3c4e5a6
Create Date: 2026-12-03

Prepara o banco para a Fase 3 (chatbot com RAG). Em SQLite não faz nada.

Na Azure a extensão precisa estar liberada no servidor (parâmetro
``azure.extensions`` contendo ``VECTOR``). Se não estiver, o comando falha; aqui
a falha vira só um aviso no log (dentro de um SAVEPOINT, para não abortar a
transação das outras migrações), porque a Fase 1 não usa pgvector e o backend não
deve deixar de subir por isso. A migração da Fase 3 repete o comando.
"""
import logging
from typing import Sequence, Union

from alembic import op

revision: str = 'e9a3c4d5f6b7'
down_revision: Union[str, None] = 'd8f2b3c4e5a6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

log = logging.getLogger("alembic.runtime.migration")


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != 'postgresql':
        return
    try:
        with bind.begin_nested():
            bind.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS vector")
    except Exception as exc:  # noqa: BLE001 — qualquer erro aqui é "extensão indisponível"
        log.warning(
            "Extensão 'vector' (pgvector) não pôde ser criada: %s. "
            "Na Azure: PostgreSQL → Server parameters → azure.extensions → marque VECTOR. "
            "O backend continua funcionando (pgvector só é usado na Fase 3).",
            str(exc).splitlines()[0],
        )


def downgrade() -> None:
    # Não remove a extensão: outros objetos do banco podem depender dela.
    pass
