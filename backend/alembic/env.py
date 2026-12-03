import os
import sys
from logging.config import fileConfig
from pathlib import Path

from sqlalchemy import engine_from_config, pool
from alembic import context
from dotenv import load_dotenv

# Carrega .env do raiz do projeto (dois níveis acima de backend/)
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

# Permite importar os models do backend
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import Base, normalizar_url
import app.models  # noqa: F401 — registra todos os models no metadata

config = context.config

# Quando chamado pelo app (app/migracoes.py) o logging já está configurado e a
# conexão vem pronta em config.attributes["connection"].
conexao_externa = config.attributes.get("connection")

if config.config_file_name is not None and conexao_externa is None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

# Usa DATABASE_URL do ambiente; fallback para o valor do alembic.ini
database_url = os.getenv("DATABASE_URL")
if database_url:
    # "%" precisa ser escapado no ConfigParser (senhas com % na URL)
    config.set_main_option("sqlalchemy.url", normalizar_url(database_url).replace("%", "%%"))

target_metadata = Base.metadata


def _configurar(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        # SQLite não altera colunas/constraints com ALTER TABLE: o modo batch recria a tabela
        render_as_batch=connection.dialect.name == "sqlite",
    )


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    if conexao_externa is not None:
        _configurar(conexao_externa)
        with context.begin_transaction():
            context.run_migrations()
        return

    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        _configurar(connection)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
