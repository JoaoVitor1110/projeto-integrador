"""add data_abertura, data_fechamento, quantidade_vagas to vagas

Revision ID: a1b2c3d4e5f6
Revises: 063891927353
Create Date: 2026-07-02

Idempotente (v2): só adiciona as colunas que faltam. Num banco novo a tabela
``vagas`` ainda não existe aqui — ela é criada completa pela baseline
(c7e1a2b3d4f5), então esta migração não faz nada.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, None] = '063891927353'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _colunas(tabela):
    insp = sa.inspect(op.get_bind())
    if not insp.has_table(tabela):
        return None
    return {c["name"] for c in insp.get_columns(tabela)}


def upgrade() -> None:
    colunas = _colunas('vagas')
    if colunas is None:
        return
    if 'data_abertura' not in colunas:
        op.add_column('vagas', sa.Column('data_abertura', sa.Date(), nullable=True))
    if 'data_fechamento' not in colunas:
        op.add_column('vagas', sa.Column('data_fechamento', sa.Date(), nullable=True))
    if 'quantidade_vagas' not in colunas:
        op.add_column('vagas', sa.Column('quantidade_vagas', sa.Integer(), nullable=False, server_default='1'))


def downgrade() -> None:
    op.drop_column('vagas', 'quantidade_vagas')
    op.drop_column('vagas', 'data_fechamento')
    op.drop_column('vagas', 'data_abertura')
