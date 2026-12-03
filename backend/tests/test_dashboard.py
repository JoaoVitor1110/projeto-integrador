"""GET /dashboard/resumo — agregados que o Streamlit calculava no navegador (tela_dashboard)."""
from datetime import date, timedelta

import pytest

from app import models
from app.models import PerfilEnum
from app.services import dashboard_service
from tests.apoio import TestingSessionLocal, client, criar_usuario, headers

HOJE = date.today()


@pytest.fixture
def cen():
    s = {}
    s["admin_id"], s["admin"] = criar_usuario(PerfilEnum.admin)
    s["r1_id"], s["r1"] = criar_usuario(PerfilEnum.recrutador, "r1@teste.com", "Rita")
    s["r2_id"], s["r2"] = criar_usuario(PerfilEnum.recrutador, "r2@teste.com", "Rui")
    s["v_id"], s["v"] = criar_usuario(PerfilEnum.visualizador)
    db = TestingSessionLocal()
    try:
        e1 = models.Empresa(nome="Alfa", setor="TI", cidade="SP", estado="SP")
        e2 = models.Empresa(nome="Beta", setor="Varejo", cidade="SP", estado="SP")
        db.add_all([e1, e2])
        db.flush()

        def vaga(titulo, emp, rec, dias, **kw):
            v = models.Vaga(titulo=titulo, local="SP", empresa_id=emp.id, recrutador_id=rec,
                            data_abertura=HOJE - timedelta(days=dias), **kw)
            db.add(v)
            db.flush()
            return v

        # Alfa/TI: 2 abertas (R1), uma com 40 dias; Beta/Varejo: 1 aberta sem recrutador, 1 encerrada (R2)
        v1 = vaga("Dev", e1, s["r1_id"], 40, modalidade="remoto", tipo_contrato="CLT", salario=8000,
                  quantidade_vagas=2, vaga_pcd=True)
        v2 = vaga("QA", e1, s["r1_id"], 10, modalidade="hibrido", tipo_contrato="PJ", salario=6000, quantidade_vagas=1)
        v3 = vaga("Caixa", e2, None, 5, modalidade="presencial", tipo_contrato="CLT", salario=2000, quantidade_vagas=3)
        v4 = vaga("Gerente", e2, s["r2_id"], 90, modalidade="presencial", tipo_contrato="CLT", salario=4000,
                  quantidade_vagas=1, status="encerrada")
        c = models.Candidato(nome="Ana", email="ana@x.com")
        c2 = models.Candidato(nome="Beto", email="beto@x.com")
        db.add_all([c, c2])
        db.flush()
        db.add_all([
            models.Candidatura(candidato_id=c.id, vaga_id=v1.id, status="pendente"),
            models.Candidatura(candidato_id=c2.id, vaga_id=v1.id, status="aprovado"),
            models.Candidatura(candidato_id=c.id, vaga_id=v3.id, status="em_analise"),
            models.Candidatura(candidato_id=c.id, vaga_id=v4.id, status="reprovado"),
        ])
        db.commit()
        s.update(v1=v1.id, v2=v2.id, v3=v3.id, v4=v4.id, e1=e1.id, e2=e2.id)
    finally:
        db.close()
    return s


def _resumo(token, **params):
    r = client.get("/dashboard/resumo", params=params, headers=headers(token))
    assert r.status_code == 200, r.text
    return r.json()


def test_exige_login_e_perfil_gestor(cen):
    assert client.get("/dashboard/resumo").status_code == 401
    assert client.get("/dashboard/resumo", headers=headers(cen["v"])).status_code == 403


def test_admin_ve_tudo(cen):
    d = _resumo(cen["admin"])
    assert d["kpis"] == {
        "total_vagas": 4, "vagas_abertas": 3, "vagas_encerradas": 1, "posicoes_disponiveis": 6,
        "vagas_pcd": 1, "sem_recrutador": 1, "abertas_mais_30_dias": 1,
    }
    assert d["candidaturas"] == {"total": 4, "pendente": 1, "em_analise": 1, "aprovado": 1, "reprovado": 1}
    assert d["por_modalidade"][0] == {"chave": "presencial", "quantidade": 2}
    assert {i["chave"]: i["quantidade"] for i in d["por_contrato"]} == {"CLT": 3, "PJ": 1}
    assert {i["nome"]: i["quantidade"] for i in d["por_recrutador"]} == {"Rita": 2, "Rui": 1, "Sem recrutador": 1}
    assert [i["nome"] for i in d["por_empresa"]] == ["Alfa", "Beta"]
    assert d["salario_medio_por_setor"] == [
        {"setor": "TI", "media": 7000.0, "quantidade": 2},
        {"setor": "Varejo", "media": 3000.0, "quantidade": 2},
    ]
    atraso = d["vagas_em_atraso"]
    assert [v["titulo"] for v in atraso] == ["Dev", "QA", "Caixa"]  # só abertas, mais antiga primeiro
    assert atraso[0]["dias_aberta"] == 40 and atraso[0]["recrutador"] == "Rita" and atraso[0]["empresa"] == "Alfa"
    assert d["clientes"] == {"ativos": 2, "mais_vagas": {"nome": "Alfa", "quantidade": 2}, "sem_retorno": 1}


def test_filtros(cen):
    d = _resumo(cen["admin"], status="aberta", modalidade="presencial")
    assert d["kpis"]["total_vagas"] == 1 and d["kpis"]["posicoes_disponiveis"] == 3
    assert d["candidaturas"]["total"] == 1
    d = _resumo(cen["admin"], empresa_id=cen["e2"])
    assert d["kpis"]["total_vagas"] == 2
    d = _resumo(cen["admin"], recrutador_id=cen["r2_id"])
    assert d["kpis"]["total_vagas"] == 1 and d["filtros"]["recrutador_id"] == cen["r2_id"]


def test_recrutador_ve_so_as_dele(cen):
    d = _resumo(cen["r1"])
    assert d["filtros"]["recrutador_id"] == cen["r1_id"]
    assert d["kpis"]["total_vagas"] == 2
    assert d["candidaturas"]["total"] == 2  # só das vagas da Rita
    assert client.get("/dashboard/resumo", params={"recrutador_id": cen["r2_id"]},
                      headers=headers(cen["r1"])).status_code == 403
    assert _resumo(cen["r1"], recrutador_id=cen["r1_id"])["kpis"]["total_vagas"] == 2


def test_banco_vazio(cen):
    db = TestingSessionLocal()
    try:
        admin = db.get(models.Usuario, cen["admin_id"])
        d = dashboard_service.resumo(db, admin, empresa_id=9999)
    finally:
        db.close()
    assert d["kpis"]["total_vagas"] == 0
    assert d["clientes"] == {"ativos": 0, "mais_vagas": None, "sem_retorno": 0}
    assert d["salario_medio_por_setor"] == [] and d["vagas_em_atraso"] == []
