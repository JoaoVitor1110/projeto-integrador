"""POST /chat — assistente por palavras-chave (porta de streamlit_app.py::_responder_chatbot)."""
import pytest

from app import models
from app.models import PerfilEnum
from tests.apoio import TestingSessionLocal, client, criar_usuario, headers


@pytest.fixture
def cen():
    s = {}
    s["admin_id"], s["admin"] = criar_usuario(PerfilEnum.admin)
    s["r1_id"], s["r1"] = criar_usuario(PerfilEnum.recrutador, "r1@teste.com", "Rita")
    s["v_id"], s["v"] = criar_usuario(PerfilEnum.visualizador, "vera@teste.com", "Vera")
    db = TestingSessionLocal()
    try:
        emp = models.Empresa(nome="Alfa", setor="TI", cidade="Campinas", estado="SP")
        db.add(emp)
        db.flush()

        def vaga(titulo, **kw):
            dados = dict(local="SP", empresa_id=emp.id, modalidade="presencial", tipo_contrato="CLT", status="aberta")
            dados.update(kw)
            v = models.Vaga(titulo=titulo, **dados)
            db.add(v)
            db.flush()
            return v

        remota = vaga("Dev Remoto", modalidade="remoto", recrutador_id=s["r1_id"])
        vaga("Estagiário", tipo_contrato="estagio")
        vaga("Consultor PJ", tipo_contrato="PJ", modalidade="hibrido")
        vaga("Analista PcD", vaga_pcd=True)
        outra = vaga("Antiga", status="encerrada")
        vera = models.Candidato(nome="Vera", email="vera@teste.com", usuario_id=s["v_id"])
        sigilo = models.Candidato(nome="Sigilosa Silva", email="sigilo@segredo.com")
        db.add_all([vera, sigilo])
        db.flush()
        db.add_all([
            models.Candidatura(candidato_id=vera.id, vaga_id=remota.id, status="aprovado"),
            models.Candidatura(candidato_id=sigilo.id, vaga_id=outra.id, status="aprovado"),
            models.Candidatura(candidato_id=sigilo.id, vaga_id=remota.id, status="pendente"),
        ])
        db.commit()
    finally:
        db.close()
    return s


def _chat(token, mensagem):
    r = client.post("/chat", json={"mensagem": mensagem}, headers=headers(token))
    assert r.status_code == 200, r.text
    return r.json()


def test_exige_login():
    assert client.post("/chat", json={"mensagem": "oi"}).status_code == 401


def test_mensagem_vazia_e_invalida(cen):
    assert client.post("/chat", json={"mensagem": ""}, headers=headers(cen["v"])).status_code == 422


def test_saudacao(cen):
    d = _chat(cen["v"], "Oi")
    assert "assistente da Agência de Empregos" in d["resposta"] and d["vagas"] == []


@pytest.mark.parametrize("pergunta,titulos", [
    ("vagas abertas", ["Dev Remoto", "Estagiário", "Consultor PJ", "Analista PcD"]),
    ("tem vaga home office?", ["Dev Remoto"]),
    ("quero estágio", ["Estagiário"]),
    ("vagas PJ", ["Consultor PJ"]),
    ("vagas híbridas", ["Consultor PJ"]),
    ("vagas pcd", ["Analista PcD"]),
    ("vagas encerradas", ["Antiga"]),
])
def test_vagas_por_palavra_chave(cen, pergunta, titulos):
    d = _chat(cen["v"], pergunta)
    assert sorted(v["titulo"] for v in d["vagas"]) == sorted(titulos)
    assert f"Encontrei **{len(titulos)}** vaga(s)" in d["resposta"]
    assert "empresa" in d["vagas"][0] and "beneficios" in d["vagas"][0]  # mesmo formato de GET /vagas


def test_temporario_sem_resultado(cen):
    d = _chat(cen["v"], "trabalho temporário")
    assert d["resposta"] == "Nenhuma vaga encontrada." and d["vagas"] == []


def test_no_maximo_10_cards(cen):
    db = TestingSessionLocal()
    try:
        for i in range(12):
            db.add(models.Vaga(titulo=f"Extra {i}", local="SP", empresa_id=1, modalidade="remoto",
                               tipo_contrato="CLT", status="aberta"))
        db.commit()
    finally:
        db.close()
    d = _chat(cen["v"], "vagas remotas")
    assert len(d["vagas"]) == 10 and "Mostrando 10 de 13" in d["resposta"]


def test_candidaturas_do_visualizador_sao_so_dele(cen):
    d = _chat(cen["v"], "candidaturas aprovadas")
    assert "1 candidatura(s) aprovada(s)" in d["resposta"]
    assert "Sigilosa" not in d["resposta"]
    d = _chat(cen["v"], "minhas candidaturas")
    assert "1 no total" in d["resposta"]


def test_candidaturas_do_recrutador_sao_das_vagas_dele(cen):
    d = _chat(cen["r1"], "candidaturas pendentes")
    assert "Sigilosa Silva" in d["resposta"]  # inscrita na vaga da Rita
    d = _chat(cen["r1"], "candidaturas aprovadas")
    assert "1 candidatura(s)" in d["resposta"]  # a aprovação da vaga encerrada não é da Rita


def test_candidatos_nao_vaza_dados_para_visualizador(cen):
    d = _chat(cen["v"], "quantos candidatos?")
    assert "sigilo@segredo.com" not in d["resposta"] and "Sigilosa" not in d["resposta"]
    assert "equipe" in d["resposta"]


def test_candidatos_para_admin_e_recrutador(cen):
    assert "sigilo@segredo.com" in _chat(cen["admin"], "listar candidatos")["resposta"]
    resposta_r1 = _chat(cen["r1"], "listar candidatos")["resposta"]
    assert "sigilo@segredo.com" in resposta_r1 and "2 candidato(s)" in resposta_r1


def test_empresas(cen):
    assert "**Alfa** (TI) — Campinas/SP" in _chat(cen["v"], "quais empresas?")["resposta"]


def test_resumo_geral(cen):
    admin = _chat(cen["admin"], "resumo geral")["resposta"]
    assert "Abertas: **4**" in admin and "Encerradas: **1**" in admin
    assert "Candidatos: **2**" in admin and "Candidaturas (3 total)" in admin
    vis = _chat(cen["v"], "resumo geral")["resposta"]
    assert "Candidatos:" not in vis and "Candidaturas (1 total)" in vis


def test_nao_entendeu(cen):
    assert "Não entendi" in _chat(cen["v"], "xyzzy")["resposta"]
