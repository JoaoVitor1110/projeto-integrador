import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

SQLITE_PADRAO = "sqlite:///./agencia_empregos.db"


def normalizar_url(url: str) -> str:
    """Aceita as formas comuns de URL do Postgres e devolve a que o SQLAlchemy entende.

    - ``postgres://...``   (formato de Heroku/Render/alguns painéis) → ``postgresql+psycopg2://...``
    - ``postgresql://...`` → ``postgresql+psycopg2://...`` (driver explícito)
    Outras URLs (ex.: SQLite) passam sem mudança.
    """
    url = url.strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg2://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg2://" + url[len("postgresql://"):]
    return url


def criar_engine(url: str):
    """Cria o engine com as opções certas para cada banco."""
    if url.startswith("sqlite"):
        # SQLite precisa de check_same_thread=False (FastAPI usa várias threads)
        return create_engine(url, connect_args={"check_same_thread": False})
    # Postgres na nuvem derruba conexões ociosas: pool_pre_ping testa antes de usar
    return create_engine(url, pool_pre_ping=True, pool_recycle=1800)


DATABASE_URL = normalizar_url(os.getenv("DATABASE_URL") or SQLITE_PADRAO)

engine = criar_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
