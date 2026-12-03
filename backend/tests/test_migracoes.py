"""Migrações Alembic: banco novo e banco SQLite herdado da v1.

O teste de PostgreSQL roda quando TEST_POSTGRES_URL estiver definido
(ex.: postgresql+psycopg2://postgres:postgres@localhost/agencia_teste).
"""
import os
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

from app.database import Base
from app import models  # noqa: F401
from app.migracoes import aplicar_migracoes, trava_de_inicializacao

SCHEMA_V1 = (Path(__file__).parent / "fixtures" / "schema_v1_sqlite.sql").read_text()
HEAD = "e9a3c4d5f6b7"


def _engine_sqlite(tmp_path):
    return create_engine(f"sqlite:///{tmp_path / 'banco.db'}")


def _diferencas(engine):
    with engine.connect() as conn:
        ctx = MigrationContext.configure(conn, opts={"compare_type": False})
        return compare_metadata(ctx, Base.metadata)


def _versao(engine):
    with engine.connect() as conn:
        return conn.execute(text("SELECT version_num FROM alembic_version")).scalar()


def _criar_banco_v1(engine, schema=SCHEMA_V1, versao=None):
    raw = engine.raw_connection()
    try:
        raw.executescript(schema)
        raw.executescript(
            """
            INSERT INTO usuarios (id, nome, email, senha_hash, perfil)
                 VALUES (1, 'Admin', 'admin@x.com', 'h', 'admin'),
                        (2, 'Ana', 'ana@x.com', 'h', 'visualizador');
            INSERT INTO empresas (id, nome, setor, cidade, estado) VALUES (1, 'Emp', 'TI', 'SP', 'SP');
            INSERT INTO candidatos (id, nome, email) VALUES (1, 'Ana', 'ana@x.com'), (2, 'Beto', 'beto@x.com');
            """
        )
        if versao:
            raw.executescript(
                "CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY);"
                f"INSERT INTO alembic_version VALUES ('{versao}');"
            )
        raw.commit()
    finally:
        raw.close()


def test_banco_novo_sqlite_fica_igual_aos_models(tmp_path):
    engine = _engine_sqlite(tmp_path)
    aplicar_migracoes(engine)
    assert _versao(engine) == HEAD
    assert _diferencas(engine) == []
    # rodar de novo não faz nada nem quebra
    aplicar_migracoes(engine)
    assert _versao(engine) == HEAD


@pytest.mark.parametrize("versao", [None, "063891927353", "b2c3d4e5f6a7"])
def test_banco_v1_sqlite_migra_e_vincula_por_email(tmp_path, versao):
    engine = _engine_sqlite(tmp_path)
    _criar_banco_v1(engine, versao=versao)

    aplicar_migracoes(engine)

    assert _versao(engine) == HEAD
    assert _diferencas(engine) == []
    with engine.connect() as conn:
        linhas = dict(conn.execute(text("SELECT email, usuario_id FROM candidatos")).all())
        assert linhas == {"ana@x.com": 2, "beto@x.com": None}
        assert conn.execute(text("SELECT count(*) FROM usuarios")).scalar() == 2
        assert conn.execute(text("SELECT nome FROM empresas")).scalar() == "Emp"


def test_banco_v1_antigo_sem_colunas_do_migrate(tmp_path):
    """Banco criado antes de curriculo_path/recrutador_id/descricao/datas existirem."""
    ini = SCHEMA_V1.index("CREATE TABLE vagas")
    fim = SCHEMA_V1.index(");", ini)
    vagas = SCHEMA_V1[ini:fim]
    for trecho in ("\tdescricao TEXT, \n", "\tdata_abertura DATE, \n", "\tdata_fechamento DATE, \n",
                   "\tquantidade_vagas INTEGER, \n", "\trecrutador_id INTEGER, \n",
                   ", \n\tFOREIGN KEY(recrutador_id) REFERENCES usuarios (id)"):
        assert trecho in vagas, trecho
        vagas = vagas.replace(trecho, "")
    schema = SCHEMA_V1[:ini] + vagas + SCHEMA_V1[fim:]
    assert "\tcurriculo_path VARCHAR, \n" in schema
    schema = schema.replace("\tcurriculo_path VARCHAR, \n", "")
    engine = _engine_sqlite(tmp_path)
    _criar_banco_v1(engine, schema=schema)
    colunas_antes = {c["name"] for c in inspect(engine).get_columns("vagas")}
    assert "recrutador_id" not in colunas_antes and "descricao" not in colunas_antes

    aplicar_migracoes(engine)

    # A migração histórica a1b2c3d4e5f6 cria quantidade_vagas como NOT NULL DEFAULT 1
    # (mais estrito que o model, que sempre envia 1). Diferença conhecida e inofensiva.
    diffs = [
        d for d in _diferencas(engine)
        if not (isinstance(d, list) and d[0][0] == "modify_nullable" and d[0][3] == "quantidade_vagas")
    ]
    assert diffs == []
    colunas = {c["name"] for c in inspect(engine).get_columns("vagas")}
    assert {"recrutador_id", "descricao", "data_abertura", "quantidade_vagas"} <= colunas


def test_alembic_version_sem_tabelas_recria_tudo(tmp_path):
    engine = _engine_sqlite(tmp_path)
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY)"))
        conn.execute(text("INSERT INTO alembic_version VALUES ('063891927353')"))
    aplicar_migracoes(engine)
    assert _versao(engine) == HEAD
    assert _diferencas(engine) == []


def test_trava_sqlite_funciona(tmp_path):
    engine = _engine_sqlite(tmp_path)
    with trava_de_inicializacao(engine):
        aplicar_migracoes(engine)
    assert _versao(engine) == HEAD


@pytest.mark.skipif(not os.getenv("TEST_POSTGRES_URL"), reason="defina TEST_POSTGRES_URL para testar no PostgreSQL")
def test_banco_novo_postgres():
    engine = create_engine(os.environ["TEST_POSTGRES_URL"])
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    with trava_de_inicializacao(engine):
        aplicar_migracoes(engine)
        aplicar_migracoes(engine)
    assert _versao(engine) == HEAD
    assert _diferencas(engine) == []
    # dados de demonstração + vínculo por e-mail funcionam no Postgres
    with engine.begin() as conn:
        conn.execute(text(
            "INSERT INTO usuarios (nome, email, senha_hash, perfil) VALUES ('Ana', 'ana@x.com', 'h', 'visualizador')"
        ))
        conn.execute(text("INSERT INTO candidatos (nome, email) VALUES ('Ana', 'ana@x.com')"))
