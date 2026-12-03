"""add descricao to vaga

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-07-02

Idempotente (v2): não faz nada se a tabela ainda não existe (banco novo) ou se a
coluna já existe (banco criado pelo create_all da v1).
"""
from alembic import op
import sqlalchemy as sa

revision = 'b2c3d4e5f6a7'
down_revision = 'a1b2c3d4e5f6'
branch_labels = None
depends_on = None


def upgrade():
    insp = sa.inspect(op.get_bind())
    if not insp.has_table('vagas'):
        return
    if 'descricao' in {c["name"] for c in insp.get_columns('vagas')}:
        return
    with op.batch_alter_table('vagas') as batch_op:
        batch_op.add_column(sa.Column('descricao', sa.Text(), nullable=True))


def downgrade():
    with op.batch_alter_table('vagas') as batch_op:
        batch_op.drop_column('descricao')
