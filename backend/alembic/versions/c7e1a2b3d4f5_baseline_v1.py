"""baseline da v1: cria as tabelas que faltarem e as colunas do antigo _migrate()

Revision ID: c7e1a2b3d4f5
Revises: b2c3d4e5f6a7
Create Date: 2026-12-03

Até a v1 o esquema era criado por ``Base.metadata.create_all()`` no main.py e as
duas primeiras migrações estavam vazias. Esta migração descreve o esquema final
da v1 de forma explícita e idempotente:

- banco novo (SQLite ou PostgreSQL): cria todas as tabelas;
- banco da v1 (criado pelo create_all): não recria nada, só adiciona
  ``candidatos.curriculo_path`` e ``vagas.recrutador_id`` se faltarem
  (o que o antigo ``_migrate()`` fazia com ALTER TABLE em try/except).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'c7e1a2b3d4f5'
down_revision: Union[str, None] = 'b2c3d4e5f6a7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PERFIL = sa.Enum('admin', 'recrutador', 'visualizador', name='perfilenum')
MODALIDADE = sa.Enum('presencial', 'remoto', 'hibrido', name='modalidadeenum')
CONTRATO = sa.Enum('CLT', 'PJ', 'temporario', 'estagio', name='tipocontratoenum')
PUBLICO = sa.Enum('masculino', 'feminino', 'ambos', name='publicoalvoenum')
STATUS_VAGA = sa.Enum('aberta', 'encerrada', name='statusvagaenum')
NIVEL = sa.Enum('obrigatorio', 'desejavel', name='nivelrequisitoenum')
STATUS_CAND = sa.Enum('pendente', 'em_analise', 'aprovado', 'reprovado', name='statuscandidaturaenum')


def _criar_se_faltar(insp, nome, *colunas, indices=()):
    if insp.has_table(nome):
        return False
    op.create_table(nome, *colunas)
    for nome_ix, cols, unico in indices:
        op.create_index(nome_ix, nome, cols, unique=unico)
    return True


def upgrade() -> None:
    insp = sa.inspect(op.get_bind())

    _criar_se_faltar(
        insp, 'usuarios',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('nome', sa.String(), nullable=False),
        sa.Column('email', sa.String(), nullable=False),
        sa.Column('senha_hash', sa.String(), nullable=False),
        sa.Column('perfil', PERFIL, nullable=False),
        indices=[('ix_usuarios_id', ['id'], False), ('ix_usuarios_email', ['email'], True)],
    )
    _criar_se_faltar(
        insp, 'empresas',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('nome', sa.String(), nullable=False),
        sa.Column('cnpj', sa.String(), nullable=True),
        sa.Column('setor', sa.String(), nullable=False),
        sa.Column('descricao', sa.Text()),
        sa.Column('cidade', sa.String(), nullable=False),
        sa.Column('estado', sa.String(2), nullable=False),
        indices=[('ix_empresas_id', ['id'], False)],
    )
    _criar_se_faltar(
        insp, 'beneficios',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('nome', sa.String(), nullable=False),
        sa.Column('descricao', sa.Text()),
        indices=[('ix_beneficios_id', ['id'], False)],
    )
    _criar_se_faltar(
        insp, 'requisitos',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('descricao', sa.Text(), nullable=False),
        sa.Column('nivel', NIVEL, nullable=False),
        indices=[('ix_requisitos_id', ['id'], False)],
    )
    vagas_criada = _criar_se_faltar(
        insp, 'vagas',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('titulo', sa.String(), nullable=False),
        sa.Column('local', sa.String(), nullable=False),
        sa.Column('descricao', sa.Text(), nullable=True),
        sa.Column('salario', sa.Float()),
        sa.Column('modalidade', MODALIDADE, nullable=False),
        sa.Column('horario', sa.String()),
        sa.Column('tipo_contrato', CONTRATO, nullable=False),
        sa.Column('publico_alvo', PUBLICO),
        sa.Column('vaga_pcd', sa.Boolean()),
        sa.Column('status', STATUS_VAGA),
        sa.Column('data_publicacao', sa.Date()),
        sa.Column('data_abertura', sa.Date()),
        sa.Column('data_fechamento', sa.Date(), nullable=True),
        sa.Column('quantidade_vagas', sa.Integer()),
        sa.Column('empresa_id', sa.Integer(), sa.ForeignKey('empresas.id'), nullable=False),
        sa.Column('recrutador_id', sa.Integer(), sa.ForeignKey('usuarios.id'), nullable=True),
        indices=[('ix_vagas_id', ['id'], False)],
    )
    _criar_se_faltar(
        insp, 'vaga_beneficio',
        sa.Column('vaga_id', sa.Integer(), sa.ForeignKey('vagas.id'), primary_key=True),
        sa.Column('beneficio_id', sa.Integer(), sa.ForeignKey('beneficios.id'), primary_key=True),
    )
    _criar_se_faltar(
        insp, 'vaga_requisito',
        sa.Column('vaga_id', sa.Integer(), sa.ForeignKey('vagas.id'), primary_key=True),
        sa.Column('requisito_id', sa.Integer(), sa.ForeignKey('requisitos.id'), primary_key=True),
    )
    candidatos_criada = _criar_se_faltar(
        insp, 'candidatos',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('nome', sa.String(), nullable=False),
        sa.Column('email', sa.String(), nullable=False, unique=True),
        sa.Column('telefone', sa.String()),
        sa.Column('cidade', sa.String()),
        sa.Column('estado', sa.String(2)),
        sa.Column('data_nascimento', sa.Date()),
        sa.Column('curriculo_path', sa.String(), nullable=True),
        indices=[('ix_candidatos_id', ['id'], False)],
    )
    _criar_se_faltar(
        insp, 'candidaturas',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('candidato_id', sa.Integer(), sa.ForeignKey('candidatos.id'), nullable=False),
        sa.Column('vaga_id', sa.Integer(), sa.ForeignKey('vagas.id'), nullable=False),
        sa.Column('data_candidatura', sa.Date()),
        sa.Column('status', STATUS_CAND),
        indices=[('ix_candidaturas_id', ['id'], False)],
    )

    # Colunas que o antigo _migrate() adicionava em bancos da v1 mais antigos
    if not candidatos_criada:
        if 'curriculo_path' not in {c['name'] for c in insp.get_columns('candidatos')}:
            op.add_column('candidatos', sa.Column('curriculo_path', sa.String(), nullable=True))
    if not vagas_criada:
        if 'recrutador_id' not in {c['name'] for c in insp.get_columns('vagas')}:
            with op.batch_alter_table('vagas') as batch_op:
                batch_op.add_column(sa.Column('recrutador_id', sa.Integer(), nullable=True))
                batch_op.create_foreign_key('fk_vagas_recrutador_id_usuarios', 'usuarios', ['recrutador_id'], ['id'])


def downgrade() -> None:
    # A baseline representa o esquema que a v1 já tinha; não há como "desfazer" com segurança.
    pass
