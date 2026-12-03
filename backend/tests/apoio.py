"""Infra compartilhada dos testes de API: banco SQLite em memória, cliente e helpers."""
import tempfile

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database import Base, get_db
from app import models
from app import auth
from app.auth import hash_senha
from app.storage import ArmazenamentoLocal, get_armazenamento

# bcrypt com custo mínimo: só para os testes ficarem rápidos
auth.pwd_context.update(bcrypt__rounds=4)

test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
PASTA_UPLOADS = tempfile.mkdtemp(prefix="curriculos_teste_")
armazenamento_teste = ArmazenamentoLocal(PASTA_UPLOADS)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
app.dependency_overrides[get_armazenamento] = lambda: armazenamento_teste
# Sem "with TestClient(...)": o lifespan (migrações/seeds no banco real) não roda nos testes.
client = TestClient(app)


def recriar_banco():
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)


def headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def criar_usuario(perfil: models.PerfilEnum, email: str | None = None, nome: str | None = None) -> tuple[int, str]:
    """Cria um usuário direto no banco e devolve (id, token)."""
    email = email or f"{perfil.value}@teste.com"
    db = TestingSessionLocal()
    try:
        u = models.Usuario(nome=nome or perfil.value, email=email, senha_hash=hash_senha("senha123"), perfil=perfil)
        db.add(u)
        db.commit()
        uid = u.id
    finally:
        db.close()
    resp = client.post("/auth/login", data={"username": email, "password": "senha123"})
    assert resp.status_code == 200
    return uid, resp.json()["access_token"]
