"""Permissões por perfil (design, seção 6, item 9 — LGPD).

Cenário:
- admin; recrutador R1 (vaga A); recrutador R2 (vaga B, e vaga E encerrada);
- V1 e V2 se cadastram por /auth/registro (candidatos C1 e C2, vinculados);
- C3 é cadastrado pelo admin (sem conta).
- Candidaturas: C1→A, C2→B, C3→B.
"""
import pytest

from app import models
from app.models import PerfilEnum
from app.services import candidatos_service, candidaturas_service
from app.services.erros import SemPermissao
from tests.apoio import TestingSessionLocal, client, criar_usuario, headers

PDF = ("cv.pdf", b"%PDF-1.4 curriculo", "application/pdf")


def _registrar(nome, email):
    r = client.post("/auth/registro", json={"nome": nome, "email": email, "senha": "senha123"})
    assert r.status_code == 200, r.text
    return r.json()["usuario"]["id"], r.json()["access_token"]


def _vaga(token, empresa_id, recrutador_id, status="aberta", titulo="Vaga"):
    r = client.post("/vagas/", json={
        "titulo": titulo, "local": "SP", "salario": 3000, "modalidade": "remoto",
        "tipo_contrato": "CLT", "empresa_id": empresa_id, "recrutador_id": recrutador_id, "status": status,
    }, headers=headers(token))
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _candidatura(token, candidato_id, vaga_id, **extra):
    return client.post("/candidaturas/", json={"candidato_id": candidato_id, "vaga_id": vaga_id, **extra},
                       headers=headers(token))


@pytest.fixture
def cen():
    s = {}
    s["admin_id"], s["admin"] = criar_usuario(PerfilEnum.admin)
    s["r1_id"], s["r1"] = criar_usuario(PerfilEnum.recrutador, "r1@teste.com")
    s["r2_id"], s["r2"] = criar_usuario(PerfilEnum.recrutador, "r2@teste.com")
    s["v1_id"], s["v1"] = _registrar("Vera Um", "v1@teste.com")
    s["v2_id"], s["v2"] = _registrar("Vitor Dois", "v2@teste.com")
    emp = client.post("/empresas/", json={"nome": "Emp", "setor": "TI", "cidade": "SP", "estado": "SP"},
                      headers=headers(s["admin"])).json()
    s["vaga_a"] = _vaga(s["admin"], emp["id"], s["r1_id"], titulo="Vaga A")
    s["vaga_b"] = _vaga(s["admin"], emp["id"], s["r2_id"], titulo="Vaga B")
    s["vaga_e"] = _vaga(s["admin"], emp["id"], s["r2_id"], status="encerrada", titulo="Vaga E")
    s["c1"] = client.get("/candidatos/me", headers=headers(s["v1"])).json()["id"]
    s["c2"] = client.get("/candidatos/me", headers=headers(s["v2"])).json()["id"]
    s["c3"] = client.post("/candidatos/", json={"nome": "Caio Tres", "email": "c3@teste.com"},
                          headers=headers(s["admin"])).json()["id"]
    s["cand_1a"] = _candidatura(s["v1"], s["c1"], s["vaga_a"]).json()["id"]
    s["cand_2b"] = _candidatura(s["v2"], s["c2"], s["vaga_b"]).json()["id"]
    s["cand_3b"] = _candidatura(s["admin"], s["c3"], s["vaga_b"]).json()["id"]
    return s


def _ids(resp):
    assert resp.status_code == 200, resp.text
    return sorted(item["id"] for item in resp.json())


# ── login obrigatório ────────────────────────────────────────────────────────

@pytest.mark.parametrize("metodo,rota", [
    ("get", "/vagas/"), ("get", "/vagas/1"), ("get", "/empresas/"), ("get", "/empresas/1"),
    ("get", "/candidatos/"), ("get", "/candidatos/1"), ("get", "/candidatos/me"), ("put", "/candidatos/me"),
    ("post", "/candidatos/"), ("put", "/candidatos/1"), ("get", "/candidatos/1/curriculo"),
    ("get", "/candidaturas/"), ("post", "/candidaturas/"), ("get", "/auth/recrutadores"),
    ("get", "/dashboard/resumo"), ("post", "/chat"),
])
def test_todo_endpoint_exige_login(metodo, rota):
    assert getattr(client, metodo)(rota).status_code == 401


def test_raiz_continua_publica():
    assert client.get("/").status_code == 200


# ── auto-cadastro e /candidatos/me ───────────────────────────────────────────

def test_registro_cria_candidato_vinculado(cen):
    r = client.get("/candidatos/me", headers=headers(cen["v1"]))
    assert r.status_code == 200
    assert r.json()["usuario_id"] == cen["v1_id"]
    assert r.json()["email"] == "v1@teste.com"


def test_registro_nao_vincula_candidato_cadastrado_pelo_admin(cen):
    _, token = _registrar("Impostor", "c3@teste.com")
    assert client.get("/candidatos/me", headers=headers(token)).status_code == 404
    assert client.get(f"/candidatos/{cen['c3']}", headers=headers(token)).status_code == 403
    r = client.put("/candidatos/me", json={"nome": "X", "email": "c3@teste.com"}, headers=headers(token))
    assert r.status_code == 400


def test_put_me_atualiza_e_nao_troca_email(cen):
    r = client.put("/candidatos/me", json={"nome": "Vera", "email": "outro@x.com", "cidade": "Santos"},
                   headers=headers(cen["v1"]))
    assert r.status_code == 200
    assert r.json()["cidade"] == "Santos" and r.json()["email"] == "v1@teste.com"


def test_put_me_cria_cadastro_para_visualizador_sem_candidato():
    _, token = criar_usuario(PerfilEnum.visualizador, "novo@teste.com")
    assert client.get("/candidatos/me", headers=headers(token)).status_code == 404
    r = client.put("/candidatos/me", json={"nome": "Novo", "email": "qualquer@x.com"}, headers=headers(token))
    assert r.status_code == 200 and r.json()["email"] == "novo@teste.com"
    assert client.get("/candidatos/me", headers=headers(token)).json()["id"] == r.json()["id"]


# ── candidatos ───────────────────────────────────────────────────────────────

def test_listar_candidatos_por_perfil(cen):
    assert _ids(client.get("/candidatos/", headers=headers(cen["admin"]))) == sorted([cen["c1"], cen["c2"], cen["c3"]])
    assert _ids(client.get("/candidatos/", headers=headers(cen["r1"]))) == [cen["c1"]]
    assert _ids(client.get("/candidatos/", headers=headers(cen["r2"]))) == sorted([cen["c2"], cen["c3"]])
    assert _ids(client.get("/candidatos/", headers=headers(cen["v1"]))) == [cen["c1"]]


def test_ver_candidato_por_perfil(cen):
    def st(token, cid):
        return client.get(f"/candidatos/{cid}", headers=headers(token)).status_code
    assert st(cen["admin"], cen["c2"]) == 200
    assert st(cen["r1"], cen["c1"]) == 200
    assert st(cen["r1"], cen["c2"]) == 403
    assert st(cen["v1"], cen["c1"]) == 200
    assert st(cen["v1"], cen["c2"]) == 403
    assert st(cen["admin"], 9999) == 404


def test_editar_candidato_por_perfil(cen):
    dados = {"nome": "Novo Nome", "email": "trocado@x.com"}
    assert client.put(f"/candidatos/{cen['c2']}", json=dados, headers=headers(cen["v1"])).status_code == 403
    assert client.put(f"/candidatos/{cen['c1']}", json=dados, headers=headers(cen["r1"])).status_code == 403
    r = client.put(f"/candidatos/{cen['c1']}", json=dados, headers=headers(cen["v1"]))
    assert r.status_code == 200 and r.json()["email"] == "v1@teste.com"
    r = client.put(f"/candidatos/{cen['c3']}", json=dados, headers=headers(cen["admin"]))
    assert r.status_code == 200 and r.json()["email"] == "trocado@x.com"
    dup = {"nome": "Dup", "email": "v2@teste.com"}
    assert client.put(f"/candidatos/{cen['c3']}", json=dup, headers=headers(cen["admin"])).status_code == 400


def test_criar_candidato_por_perfil(cen):
    dados = {"nome": "Z", "email": "z@x.com"}
    assert client.post("/candidatos/", json=dados, headers=headers(cen["r1"])).status_code == 403
    assert client.post("/candidatos/", json=dados, headers=headers(cen["v1"])).status_code == 400  # já tem
    assert client.post("/candidatos/", json={"nome": "D", "email": "c3@teste.com"},
                       headers=headers(cen["admin"])).status_code == 400  # e-mail repetido
    _, token = criar_usuario(PerfilEnum.visualizador, "sem@teste.com")
    r = client.post("/candidatos/", json=dados, headers=headers(token))
    assert r.status_code == 200 and r.json()["email"] == "sem@teste.com" and r.json()["usuario_id"]


def test_excluir_candidato_so_admin_e_remove_candidaturas(cen):
    assert client.delete(f"/candidatos/{cen['c1']}", headers=headers(cen["v1"])).status_code == 403
    assert client.delete(f"/candidatos/{cen['c2']}", headers=headers(cen["admin"])).status_code == 204
    assert cen["cand_2b"] not in _ids(client.get("/candidaturas/", headers=headers(cen["admin"])))


# ── currículo ────────────────────────────────────────────────────────────────

def test_curriculo_por_perfil(cen):
    def up(token, cid, arquivo=PDF):
        return client.post(f"/candidatos/{cid}/curriculo", files={"file": arquivo}, headers=headers(token))

    def down(token, cid):
        return client.get(f"/candidatos/{cid}/curriculo", headers=headers(token))

    assert up(cen["v1"], cen["c2"]).status_code == 403
    assert up(cen["r1"], cen["c1"]).status_code == 403
    assert up(cen["v1"], cen["c1"], ("a.txt", b"x", "text/plain")).status_code == 400
    r = up(cen["v1"], cen["c1"])
    assert r.status_code == 200 and r.json()["curriculo_path"].startswith(f"candidato_{cen['c1']}_")

    r = down(cen["v1"], cen["c1"])
    assert r.status_code == 200 and r.content == PDF[1]
    assert r.headers["content-type"] == "application/pdf"
    assert "curriculo_Vera_Um.pdf" in r.headers["content-disposition"]
    assert down(cen["r1"], cen["c1"]).status_code == 200   # C1 se inscreveu na vaga do R1
    assert down(cen["r2"], cen["c1"]).status_code == 403
    assert down(cen["v2"], cen["c1"]).status_code == 403
    assert down(cen["admin"], cen["c1"]).status_code == 200
    assert down(cen["admin"], cen["c2"]).status_code == 404  # sem currículo


def test_trocar_curriculo_apaga_o_anterior(cen):
    from tests.apoio import armazenamento_teste
    primeiro = client.post(f"/candidatos/{cen['c1']}/curriculo", files={"file": PDF},
                           headers=headers(cen["v1"])).json()["curriculo_path"]
    client.post(f"/candidatos/{cen['c1']}/curriculo", files={"file": PDF}, headers=headers(cen["v1"]))
    assert not (armazenamento_teste.pasta / primeiro).exists()


# ── candidaturas ─────────────────────────────────────────────────────────────

def test_listar_candidaturas_por_perfil(cen):
    todas = sorted([cen["cand_1a"], cen["cand_2b"], cen["cand_3b"]])
    assert _ids(client.get("/candidaturas/", headers=headers(cen["admin"]))) == todas
    assert _ids(client.get("/candidaturas/", headers=headers(cen["r1"]))) == [cen["cand_1a"]]
    assert _ids(client.get("/candidaturas/", headers=headers(cen["r2"]))) == sorted([cen["cand_2b"], cen["cand_3b"]])
    assert _ids(client.get("/candidaturas/", headers=headers(cen["v1"]))) == [cen["cand_1a"]]
    r = client.get("/candidaturas/", params={"vaga_id": cen["vaga_b"]}, headers=headers(cen["v1"]))
    assert _ids(r) == []


def test_ver_candidatura_por_perfil(cen):
    def st(token, cid):
        return client.get(f"/candidaturas/{cid}", headers=headers(token)).status_code
    assert st(cen["v1"], cen["cand_1a"]) == 200
    assert st(cen["v1"], cen["cand_2b"]) == 403
    assert st(cen["r1"], cen["cand_2b"]) == 403
    assert st(cen["r2"], cen["cand_3b"]) == 200


def test_criar_candidatura_regras(cen):
    assert _candidatura(cen["v1"], cen["c2"], cen["vaga_a"]).status_code == 403          # outro candidato
    r = _candidatura(cen["v1"], cen["c1"], cen["vaga_b"], status="aprovado")
    assert r.status_code == 200 and r.json()["status"] == "pendente"                      # sempre pendente
    assert _candidatura(cen["v1"], cen["c1"], cen["vaga_b"]).status_code == 400          # duplicada
    assert _candidatura(cen["v1"], cen["c1"], cen["vaga_e"]).status_code == 400          # vaga encerrada
    assert _candidatura(cen["v1"], cen["c1"], 9999).status_code == 404
    assert _candidatura(cen["r1"], cen["c3"], cen["vaga_a"]).status_code == 200          # vaga do R1
    assert _candidatura(cen["r1"], cen["c1"], cen["vaga_e"]).status_code == 403          # vaga do R2


def test_status_candidatura_por_perfil(cen):
    def put(token, cid):
        return client.put(f"/candidaturas/{cid}/status", json={"status": "em_analise"}, headers=headers(token))
    assert put(cen["v1"], cen["cand_1a"]).status_code == 403
    assert put(cen["r1"], cen["cand_2b"]).status_code == 403
    assert put(cen["r1"], cen["cand_1a"]).status_code == 200
    assert put(cen["admin"], cen["cand_2b"]).json()["status"] == "em_analise"


# ── vagas, usuários e integridade ────────────────────────────────────────────

def test_visualizador_nao_escreve_vagas_nem_empresas(cen):
    assert client.delete(f"/vagas/{cen['vaga_a']}", headers=headers(cen["v1"])).status_code == 403
    assert client.patch(f"/vagas/{cen['vaga_a']}/recrutador", json={"recrutador_id": None},
                        headers=headers(cen["v1"])).status_code == 403
    assert client.get("/auth/usuarios", headers=headers(cen["r1"])).status_code == 403


def test_put_vaga_parcial_mantem_recrutador_e_atualiza_beneficios(cen):
    r = client.put(f"/vagas/{cen['vaga_a']}", json={
        "titulo": "Vaga A2", "local": "SP", "modalidade": "hibrido", "tipo_contrato": "PJ", "empresa_id": 1,
        "beneficios_nomes": ["VR", "VT"],
    }, headers=headers(cen["r1"]))
    assert r.status_code == 200
    assert r.json()["recrutador"]["id"] == cen["r1_id"]
    assert sorted(b["nome"] for b in r.json()["beneficios"]) == ["VR", "VT"]


def test_excluir_vaga_com_candidaturas(cen):
    assert client.delete(f"/vagas/{cen['vaga_b']}", headers=headers(cen["r2"])).status_code == 204
    assert _ids(client.get("/candidaturas/", headers=headers(cen["admin"]))) == [cen["cand_1a"]]


def test_excluir_recrutador_solta_as_vagas(cen):
    assert client.delete(f"/auth/usuarios/{cen['r1_id']}", headers=headers(cen["admin"])).status_code == 204
    vaga = client.get(f"/vagas/{cen['vaga_a']}", headers=headers(cen["admin"])).json()
    assert vaga["recrutador"] is None and vaga["recrutador_id"] is None


def test_vaga_com_empresa_inexistente_da_404(cen):
    r = client.post("/vagas/", json={"titulo": "X", "local": "SP", "modalidade": "remoto",
                                     "tipo_contrato": "CLT", "empresa_id": 999}, headers=headers(cen["admin"]))
    assert r.status_code == 404


# ── os serviços aplicam as regras sem passar pelo HTTP (uso futuro pelo LangChain) ──

def test_servicos_aplicam_permissoes_diretamente(cen):
    db = TestingSessionLocal()
    try:
        v1 = db.get(models.Usuario, cen["v1_id"])
        assert [c.id for c in candidatos_service.listar(db, v1)] == [cen["c1"]]
        with pytest.raises(SemPermissao):
            candidatos_service.obter(db, v1, cen["c2"])
        assert [c.id for c in candidaturas_service.listar(db, v1)] == [cen["cand_1a"]]
    finally:
        db.close()
