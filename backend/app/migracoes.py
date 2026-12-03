"""Migrações do banco (Alembic) rodadas no startup do backend.

Substitui o antigo ``create_all()`` + ``_migrate()`` do main.py. O Alembic é a
única fonte do esquema: as migrações são idempotentes, então funcionam tanto num
banco vazio (SQLite ou PostgreSQL) quanto num banco SQLite que já existia na v1.

Com o Gunicorn há vários *workers*, e cada um executa o startup. Para que só um
migre (e semeie) por vez, ``trava_de_inicializacao`` usa:
- PostgreSQL: ``pg_advisory_lock`` (trava do próprio banco, vale entre máquinas);
- SQLite: ``flock`` num arquivo ``.lock`` ao lado do banco (quando o SO suporta).
Quem chega depois espera, encontra o banco já em ``head`` e não faz nada.

Uso manual (opcional):  ``cd backend && python -m app.migracoes``
"""
import contextlib
import logging
import os
import tempfile
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

log = logging.getLogger("app.migracoes")

BACKEND_DIR = Path(__file__).resolve().parents[1]
CHAVE_TRAVA_PG = 72_410_001  # número arbitrário e fixo que identifica "inicialização do banco"


def _config_alembic() -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    return cfg


def _arquivo_trava_sqlite(engine: Engine) -> str:
    banco = engine.url.database
    if banco and banco != ":memory:":
        return os.path.abspath(banco) + ".lock"
    return os.path.join(tempfile.gettempdir(), "agencia_empregos_migracao.lock")


@contextlib.contextmanager
def trava_de_inicializacao(engine: Engine):
    """Garante que só um processo por vez rode migrações/seeds."""
    if engine.dialect.name == "postgresql":
        with engine.connect() as conn:
            conn.execute(text("SELECT pg_advisory_lock(:k)"), {"k": CHAVE_TRAVA_PG})
            conn.commit()
            try:
                yield
            finally:
                conn.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": CHAVE_TRAVA_PG})
                conn.commit()
        return

    try:
        import fcntl  # não existe no Windows (dev local roda um processo só)
    except ImportError:
        yield
        return
    with open(_arquivo_trava_sqlite(engine), "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def _versao_sem_tabelas(engine: Engine) -> bool:
    """alembic_version existe mas as tabelas não (ex.: banco gerado pelo antigo
    ``RUN alembic upgrade head || true`` do Dockerfile). Nesse caso refazemos do zero."""
    insp = inspect(engine)
    return insp.has_table("alembic_version") and not insp.has_table("usuarios")


def aplicar_migracoes(engine: Engine) -> None:
    """Leva o banco até a última migração (``alembic upgrade head``). Não usa trava."""
    cfg = _config_alembic()
    if _versao_sem_tabelas(engine):
        log.warning("alembic_version sem tabelas: recriando o esquema do zero")
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM alembic_version"))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
    log.info("Banco na última migração (%s)", engine.dialect.name)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    from app.database import engine as _engine

    with trava_de_inicializacao(_engine):
        aplicar_migracoes(_engine)
