"""candidatos.usuario_id: vínculo candidato ↔ conta de login (LGPD)

Revision ID: d8f2b3c4e5a6
Revises: c7e1a2b3d4f5
Create Date: 2026-12-03

- Nova coluna ``candidatos.usuario_id`` (FK → usuarios.id, única, nula para
  candidatos cadastrados pelo admin).
- Preenche o vínculo para os candidatos cujo e-mail é exatamente igual ao de um
  usuário (na v1 esse "vínculo" era feito comparando e-mails no navegador).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'd8f2b3c4e5a6'
down_revision: Union[str, None] = 'c7e1a2b3d4f5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if 'usuario_id' not in {c['name'] for c in insp.get_columns('candidatos')}:
        with op.batch_alter_table('candidatos') as batch_op:
            batch_op.add_column(sa.Column('usuario_id', sa.Integer(), nullable=True))
            batch_op.create_unique_constraint('uq_candidatos_usuario_id', ['usuario_id'])
            batch_op.create_foreign_key(
                'fk_candidatos_usuario_id_usuarios', 'usuarios',
                ['usuario_id'], ['id'], ondelete='SET NULL',
            )

    # e-mail igual (exato) → vincula. E-mails são únicos nas duas tabelas,
    # então cada candidato casa com no máximo um usuário e vice-versa.
    bind.execute(sa.text(
        """
        UPDATE candidatos
           SET usuario_id = (SELECT u.id FROM usuarios u WHERE u.email = candidatos.email)
         WHERE usuario_id IS NULL
           AND EXISTS (SELECT 1 FROM usuarios u WHERE u.email = candidatos.email)
        """
    ))


def downgrade() -> None:
    with op.batch_alter_table('candidatos') as batch_op:
        batch_op.drop_constraint('fk_candidatos_usuario_id_usuarios', type_='foreignkey')
        batch_op.drop_constraint('uq_candidatos_usuario_id', type_='unique')
        batch_op.drop_column('usuario_id')
