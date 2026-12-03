from app import models
from tests.apoio import client, criar_usuario


def _criar_usuario(perfil: models.PerfilEnum) -> str:
    return criar_usuario(perfil)[1]


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _criar_empresa(token: str) -> dict:
    r = client.post("/empresas/", json={
        "nome": "Emp Teste", "cnpj": "11.111.111/0001-11",
        "setor": "TI", "cidade": "SP", "estado": "SP",
    }, headers=_headers(token))
    assert r.status_code == 200
    return r.json()


# ── testes gerais ────────────────────────────────────────────────────────────

def test_root():
    r = client.get("/")
    assert r.status_code == 200
    assert r.json()["message"] == "Agência de Empregos API"


# ── testes de auth ────────────────────────────────────────────────────────────

def test_login_correto():
    _criar_usuario(models.PerfilEnum.visualizador)
    # login já testado dentro de _criar_usuario, só verificamos /me
    token = _criar_usuario(models.PerfilEnum.admin)
    r = client.get("/auth/me", headers=_headers(token))
    assert r.status_code == 200
    assert r.json()["perfil"] == "admin"


def test_login_senha_errada():
    _criar_usuario(models.PerfilEnum.visualizador)
    r = client.post("/auth/login", data={"username": "visualizador@teste.com", "password": "errada"})
    assert r.status_code == 401


def test_token_invalido_retorna_401():
    r = client.get("/auth/me", headers={"Authorization": "Bearer token-invalido"})
    assert r.status_code == 401


# ── proteção de endpoints ────────────────────────────────────────────────────

def test_criar_empresa_sem_token_retorna_401():
    r = client.post("/empresas/", json={
        "nome": "X", "cnpj": "00.000.000/0001-00", "setor": "X", "cidade": "X", "estado": "SP"
    })
    assert r.status_code == 401


def test_criar_empresa_visualizador_retorna_403():
    token = _criar_usuario(models.PerfilEnum.visualizador)
    r = client.post("/empresas/", json={
        "nome": "X", "cnpj": "00.000.000/0001-00", "setor": "X", "cidade": "X", "estado": "SP"
    }, headers=_headers(token))
    assert r.status_code == 403


def test_criar_empresa_admin_ok():
    token = _criar_usuario(models.PerfilEnum.admin)
    emp = _criar_empresa(token)
    assert emp["nome"] == "Emp Teste"


def test_criar_vaga_recrutador_ok():
    token = _criar_usuario(models.PerfilEnum.recrutador)
    emp = _criar_empresa(_criar_usuario(models.PerfilEnum.admin))
    r = client.post("/vagas/", json={
        "titulo": "Dev", "local": "SP", "salario": 5000,
        "modalidade": "remoto", "tipo_contrato": "CLT",
        "publico_alvo": "ambos", "vaga_pcd": False,
        "status": "aberta", "empresa_id": emp["id"],
    }, headers=_headers(token))
    assert r.status_code == 200
    assert r.json()["titulo"] == "Dev"


def test_criar_vaga_sem_token_retorna_401():
    r = client.post("/vagas/", json={
        "titulo": "Dev", "local": "SP", "salario": 5000,
        "modalidade": "remoto", "tipo_contrato": "CLT",
        "publico_alvo": "ambos", "vaga_pcd": False,
        "status": "aberta", "empresa_id": 1,
    })
    assert r.status_code == 401


def test_listar_vagas_exige_login():
    # v2 (design, seção 6, item 9): todo endpoint exige login
    assert client.get("/vagas/").status_code == 401
    token = _criar_usuario(models.PerfilEnum.visualizador)
    r = client.get("/vagas/", headers=_headers(token))
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_criar_candidato_exige_login():
    # v2: antes era público; agora sem token → 401 e o admin cadastra normalmente
    dados = {"nome": "João", "email": "joao@email.com", "cidade": "SP", "estado": "SP"}
    assert client.post("/candidatos/", json=dados).status_code == 401
    r = client.post("/candidatos/", json=dados, headers=_headers(_criar_usuario(models.PerfilEnum.admin)))
    assert r.status_code == 200
    assert r.json()["nome"] == "João"


def test_senha_nao_exposta():
    token = _criar_usuario(models.PerfilEnum.admin)
    r = client.get("/auth/me", headers=_headers(token))
    assert "senha" not in r.json()
    assert "senha_hash" not in r.json()
