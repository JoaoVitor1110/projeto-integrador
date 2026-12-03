"""Dashboard: agregados que a v1 calculava no navegador (streamlit_app.py::tela_dashboard).

Mesmos KPIs e filtros (recrutador, status, modalidade, empresa). Recrutador vê só
as vagas dele; visualizador não acessa. Na v1 as contagens de candidaturas eram
sempre de todas as vagas; aqui consideram as vagas do recorte filtrado.
"""
from collections import Counter
from datetime import date
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app import models
from app.models import ModalidadeEnum, StatusCandidaturaEnum, StatusVagaEnum
from app.services import permissoes, vagas_service
from app.services.vagas_service import FiltrosVaga

DIAS_ALERTA = 30
TOP_EMPRESAS = 8
TOP_ATRASO = 15


def _valor(enum_ou_str):
    return getattr(enum_ou_str, "value", enum_ou_str)


def _contagem(valores) -> list[dict]:
    return [{"chave": _valor(k), "quantidade": n}
            for k, n in sorted(Counter(valores).items(), key=lambda kv: (-kv[1], str(_valor(kv[0]))))]


def _dias_aberta(vaga: models.Vaga, hoje: date) -> int:
    ref = vaga.data_abertura or vaga.data_publicacao
    return (hoje - ref).days if ref else 0


def resumo(
    db: Session,
    atual: models.Usuario,
    recrutador_id: Optional[int] = None,
    status: Optional[StatusVagaEnum] = None,
    modalidade: Optional[ModalidadeEnum] = None,
    empresa_id: Optional[int] = None,
    hoje: Optional[date] = None,
) -> dict:
    permissoes.exigir_gestor(atual)
    if permissoes.eh_recrutador(atual):
        if recrutador_id is not None and recrutador_id != atual.id:
            raise permissoes.negar(atual)
        recrutador_id = atual.id
    hoje = hoje or date.today()

    filtros = FiltrosVaga(modalidade=modalidade, status=status, recrutador_id=recrutador_id, empresa_id=empresa_id)
    vagas = vagas_service.listar(db, atual, filtros)
    abertas = [v for v in vagas if v.status == StatusVagaEnum.aberta]
    encerradas = [v for v in vagas if v.status == StatusVagaEnum.encerrada]

    # Candidaturas das vagas do recorte (e visíveis ao perfil)
    ids = [v.id for v in vagas]
    por_status = {}
    if ids:
        q = permissoes.filtrar_candidaturas(db.query(models.Candidatura), atual)
        por_status = dict(
            q.filter(models.Candidatura.vaga_id.in_(ids))
            .with_entities(models.Candidatura.status, func.count(models.Candidatura.id))
            .group_by(models.Candidatura.status).all()
        )
    candidaturas = {s.value: por_status.get(s, 0) for s in StatusCandidaturaEnum}
    candidaturas = {"total": sum(candidaturas.values()), **candidaturas}

    # Vagas por recrutador
    rec = Counter((v.recrutador.id, v.recrutador.nome) if v.recrutador else (None, "Sem recrutador") for v in vagas)
    por_recrutador = [{"recrutador_id": rid, "nome": nome, "quantidade": n}
                      for (rid, nome), n in sorted(rec.items(), key=lambda kv: (-kv[1], kv[0][1]))]

    # Top empresas
    emp = Counter((v.empresa.id, v.empresa.nome) for v in vagas)
    por_empresa = [{"empresa_id": eid, "nome": nome, "quantidade": n}
                   for (eid, nome), n in sorted(emp.items(), key=lambda kv: (-kv[1], kv[0][1]))[:TOP_EMPRESAS]]

    # Salário médio por setor
    salarios: dict[str, list[float]] = {}
    for v in vagas:
        if v.salario:
            salarios.setdefault(v.empresa.setor or "Outros", []).append(v.salario)
    salario_medio = sorted(
        ({"setor": setor, "media": round(sum(vals) / len(vals), 2), "quantidade": len(vals)}
         for setor, vals in salarios.items()),
        key=lambda item: -item["media"],
    )

    # Vagas abertas há mais tempo
    com_dias = sorted(((v, _dias_aberta(v, hoje)) for v in abertas), key=lambda par: -par[1])
    vagas_em_atraso = [
        {"id": v.id, "titulo": v.titulo, "empresa": v.empresa.nome, "modalidade": _valor(v.modalidade),
         "dias_aberta": dias, "recrutador": v.recrutador.nome if v.recrutador else None}
        for v, dias in com_dias if dias > 0
    ][:TOP_ATRASO]

    # Métricas de clientes (empresas com vagas abertas)
    emp_abertas = Counter(v.empresa.nome for v in abertas)
    mais = max(emp_abertas.items(), key=lambda kv: kv[1]) if emp_abertas else None

    return {
        "filtros": {
            "recrutador_id": recrutador_id, "status": _valor(status),
            "modalidade": _valor(modalidade), "empresa_id": empresa_id,
        },
        "kpis": {
            "total_vagas": len(vagas),
            "vagas_abertas": len(abertas),
            "vagas_encerradas": len(encerradas),
            "posicoes_disponiveis": sum(v.quantidade_vagas or 1 for v in abertas),
            "vagas_pcd": sum(1 for v in vagas if v.vaga_pcd),
            "sem_recrutador": sum(1 for v in abertas if not v.recrutador_id),
            "abertas_mais_30_dias": sum(1 for v in abertas if _dias_aberta(v, hoje) >= DIAS_ALERTA),
        },
        "candidaturas": candidaturas,
        "por_recrutador": por_recrutador,
        "por_modalidade": _contagem(v.modalidade for v in vagas),
        "por_contrato": _contagem(v.tipo_contrato for v in vagas),
        "por_empresa": por_empresa,
        "salario_medio_por_setor": salario_medio,
        "vagas_em_atraso": vagas_em_atraso,
        "clientes": {
            "ativos": len(emp_abertas),
            "mais_vagas": {"nome": mais[0], "quantidade": mais[1]} if mais else None,
            "sem_retorno": len({v.empresa.nome for v in abertas if not v.recrutador_id}),
        },
    }
