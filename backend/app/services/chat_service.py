"""Assistente por palavras-chave (``POST /chat``).

Porta de ``streamlit_app.py::_responder_chatbot`` (v1) para o backend, para que a
tela de chat não mude quando o motor virar LangChain (Fase 3). A ordem dos testes
de palavras-chave e os textos são os mesmos da v1; a diferença é que os dados vêm
dos **serviços** com o usuário atual, então o chat respeita as mesmas permissões
da API: candidato só vê as próprias candidaturas e não lista candidatos;
recrutador vê os das vagas dele.
"""
from collections import Counter
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app import models
from app.models import ModalidadeEnum, StatusVagaEnum, TipoContratoEnum
from app.services import candidatos_service, candidaturas_service, empresas_service, permissoes, vagas_service
from app.services.vagas_service import FiltrosVaga

MAX_CARDS = 10


@dataclass
class RespostaChat:
    resposta: str
    vagas: list = field(default_factory=list)  # até 10 vagas (mesmo formato de GET /vagas) para os cards


def _tem(q: str, *termos: str) -> bool:
    return any(t in q for t in termos)


# ── consultas (sempre pelos serviços, com o usuário atual) ───────────────────

def _vagas(db, atual, **filtros) -> list[models.Vaga]:
    return vagas_service.listar(db, atual, FiltrosVaga(**filtros))


def _vagas_abertas(db, atual, **filtros):
    return _vagas(db, atual, status=StatusVagaEnum.aberta, **filtros)


def _formatar_vagas(vagas) -> RespostaChat:
    if not vagas:
        return RespostaChat("Nenhuma vaga encontrada.")
    total = len(vagas)
    if total > MAX_CARDS:
        footer = f"\n_Mostrando {MAX_CARDS} de {total} — clique em **Ver vaga** para abrir os detalhes._"
    else:
        footer = "\n_Clique em **Ver vaga** para abrir os detalhes._"
    return RespostaChat(f"Encontrei **{total}** vaga(s):{footer}", vagas[:MAX_CARDS])


def _lista_candidaturas(db, atual, status, vazio, titulo) -> RespostaChat:
    lista = candidaturas_service.listar(db, atual, status=status)
    if not lista:
        return RespostaChat(vazio)
    nomes = "\n".join(f"- **{c.vaga.titulo}** → {c.candidato.nome}" for c in lista[:10])
    return RespostaChat(f"{titulo.format(n=len(lista))}\n\n{nomes}")


# ── respostas fixas ──────────────────────────────────────────────────────────

SAUDACOES = ["oi", "olá", "ola", "boa tarde", "bom dia", "boa noite", "hey", "hello", "oi tudo bem", "tudo bem"]

TEXTO_SAUDACAO = (
    "👋 Olá! Sou o assistente da Agência de Empregos.\n\n"
    "Posso te ajudar com:\n"
    "- 📋 **Vagas** abertas, remotas, presenciais, híbridas\n"
    "- 💼 **Contratos** CLT, PJ, Estágio, Temporário\n"
    "- ♿ **Vagas PcD**\n"
    "- 📨 **Candidaturas** (pendentes, aprovadas, reprovadas)\n"
    "- 📊 **Resumo geral** dos dados do sistema\n\n"
    "O que deseja consultar?"
)

TEXTO_NAO_ENTENDI = (
    "🤔 Não entendi sua pergunta. Tente perguntar sobre:\n\n"
    "**Vagas:**\n"
    "› _vagas abertas_ · _vagas remotas_ · _vagas presenciais_ · _vagas híbridas_\n"
    "› _vagas CLT_ · _vagas PJ_ · _estágio_ · _temporário_ · _vagas PcD_\n\n"
    "**Candidaturas:**\n"
    "› _candidaturas pendentes_ · _aprovadas_ · _reprovadas_ · _em análise_\n\n"
    "**Dados:**\n"
    "› _resumo geral_ · _quantas empresas_ · _quantos candidatos_\n\n"
    "Ou use os botões de atalho acima! 👆"
)

TEXTO_CANDIDATOS_RESTRITO = (
    "🔒 A consulta de candidatos é restrita à equipe da agência (dados pessoais protegidos pela LGPD).\n\n"
    "Para ver ou editar o seu cadastro, acesse **Minhas candidaturas**."
)


def responder(db: Session, atual: models.Usuario, mensagem: str) -> RespostaChat:
    q = mensagem.lower().strip()

    # SAUDAÇÕES
    if q in SAUDACOES:
        return RespostaChat(TEXTO_SAUDACAO)

    # VAGAS ENCERRADAS / FECHADAS
    if _tem(q, "encerrada", "encerradas", "fechada", "fechadas", "inativa", "inativas"):
        vagas = _vagas(db, atual, status=StatusVagaEnum.encerrada)
        return _formatar_vagas(vagas) if vagas else RespostaChat("✅ Não há vagas encerradas no momento.")

    # REMOTO / HOME OFFICE
    if _tem(q, "remoto", "remota", "remotas", "home office", "trabalho remoto", "trabalhar de casa",
            "de casa", "online", "a distância", "a distancia"):
        return _formatar_vagas(_vagas_abertas(db, atual, modalidade=ModalidadeEnum.remoto))

    # HÍBRIDO
    if _tem(q, "híbrido", "hibrido", "híbrida", "hibrida", "semi presencial", "semipresencial"):
        return _formatar_vagas(_vagas_abertas(db, atual, modalidade=ModalidadeEnum.hibrido))

    # PRESENCIAL
    if _tem(q, "presencial", "presenciais", "no escritório", "no escritorio", "ir ao escritório",
            "trabalho presencial"):
        return _formatar_vagas(_vagas_abertas(db, atual, modalidade=ModalidadeEnum.presencial))

    # PcD
    if _tem(q, "pcd", "pca", "deficiência", "deficiencia", "deficiente", "deficientes", "acessibilidade",
            "inclusão", "inclusao", "pessoa com deficiência", "portador"):
        return _formatar_vagas(_vagas_abertas(db, atual, vaga_pcd=True))

    # CLT
    if _tem(q, "clt", "carteira assinada", "carteira de trabalho", "registro em carteira", "com registro",
            "contrato clt", "vínculo clt"):
        return _formatar_vagas(_vagas_abertas(db, atual, tipo_contrato=TipoContratoEnum.CLT))

    # PJ
    if q == "pj" or _tem(q, " pj", "pj ", "pessoa jurídica", "pessoa juridica", "contrato pj", "trabalho pj",
                         "nota fiscal", "cnpj"):
        return _formatar_vagas(_vagas_abertas(db, atual, tipo_contrato=TipoContratoEnum.PJ))

    # ESTÁGIO
    if _tem(q, "estágio", "estagio", "estagiário", "estagiaria", "estágiario", "estagiar",
            "vaga de estágio", "oportunidade de estágio"):
        return _formatar_vagas(_vagas_abertas(db, atual, tipo_contrato=TipoContratoEnum.estagio))

    # TEMPORÁRIO
    if _tem(q, "temporário", "temporario", "temporária", "temporaria", "contrato temporário",
            "trabalho temporário"):
        return _formatar_vagas(_vagas_abertas(db, atual, tipo_contrato=TipoContratoEnum.temporario))

    # VAGAS ABERTAS — GERAL
    if _tem(q, "vaga", "vagas", "aberta", "abertas", "disponível", "disponivel", "disponíveis", "disponiveis",
            "emprego", "empregos", "oportunidade", "oportunidades", "trabalho", "trabalhos", "posição", "posicao",
            "posições", "posicoes", "oferta", "ofertas", "cargo", "cargos", "quais são as vagas", "ver vagas",
            "mostrar vagas", "listar vagas", "tem vaga", "tem vagas", "quero ver vagas", "quero vagas",
            "que vagas tem", "quais vagas"):
        return _formatar_vagas(_vagas_abertas(db, atual))

    # CANDIDATURAS APROVADAS
    if _tem(q, "aprovad", "aprovação", "aprovacao", "fui aprovado", "candidato aprovado"):
        return _lista_candidaturas(db, atual, "aprovado", "✅ Nenhuma candidatura aprovada no momento.",
                                   "✅ **{n} candidatura(s) aprovada(s):**")

    # CANDIDATURAS REPROVADAS
    if _tem(q, "reprovad", "reprovação", "reprovacao", "rejeitad", "negad"):
        return _lista_candidaturas(db, atual, "reprovado", "❌ Nenhuma candidatura reprovada no momento.",
                                   "❌ **{n} candidatura(s) reprovada(s):**")

    # CANDIDATURAS EM ANÁLISE
    if _tem(q, "análise", "analise", "em análise", "em analise", "sendo analisad", "em avaliação",
            "em avaliacao"):
        return _lista_candidaturas(db, atual, "em_analise", "🔍 Nenhuma candidatura em análise no momento.",
                                   "🔍 **{n} candidatura(s) em análise:**")

    # CANDIDATURAS PENDENTES
    if _tem(q, "pendente", "pendentes", "aguardando", "sem resposta", "não respondida", "nao respondida"):
        return _lista_candidaturas(db, atual, "pendente", "⏳ Nenhuma candidatura pendente no momento.",
                                   "⏳ **{n} candidatura(s) pendente(s):**")

    # CANDIDATURAS — GERAL
    if _tem(q, "candidatura", "candidaturas", "inscrição", "inscricao", "inscrições", "inscricoes", "apliquei",
            "me candidatei", "me inscrevi", "candidatei", "quantas candidaturas", "ver candidaturas",
            "listar candidaturas", "mostrar candidaturas"):
        cands = candidaturas_service.listar(db, atual)
        if not cands:
            return RespostaChat("📋 Nenhuma candidatura encontrada no sistema.")
        contagem = Counter(c.status.value for c in cands)
        return RespostaChat(
            f"📋 **Resumo de candidaturas — {len(cands)} no total:**\n\n"
            f"- ⏳ Pendentes: **{contagem.get('pendente', 0)}**\n"
            f"- 🔍 Em análise: **{contagem.get('em_analise', 0)}**\n"
            f"- ✅ Aprovadas: **{contagem.get('aprovado', 0)}**\n"
            f"- ❌ Reprovadas: **{contagem.get('reprovado', 0)}**"
        )

    # CANDIDATOS (dados pessoais: só para a equipe, e só o que o perfil pode ver)
    if _tem(q, "candidato", "candidatos", "quantos candidatos", "pessoas cadastradas", "pessoas inscritas",
            "usuários cadastrados", "usuarios cadastrados", "ver candidatos", "listar candidatos",
            "mostrar candidatos", "quem se cadastrou", "quem se inscreveu"):
        if not permissoes.eh_gestor(atual):
            return RespostaChat(TEXTO_CANDIDATOS_RESTRITO)
        cands = candidatos_service.listar(db, atual)
        if not cands:
            return RespostaChat("👤 Nenhum candidato cadastrado no sistema.")
        nomes = "\n".join(f"- {c.nome} ({c.email or ''})" for c in cands[:10])
        total = len(cands)
        footer = f"\n\n_Mostrando 10 de {total}._" if total > 10 else ""
        return RespostaChat(f"👤 **{total} candidato(s) cadastrado(s):**\n\n{nomes}{footer}")

    # EMPRESAS
    if _tem(q, "empresa", "empresas", "quantas empresas", "parceiros", "clientes", "ver empresas",
            "listar empresas", "mostrar empresas", "quais empresas", "quais são as empresas", "que empresas"):
        emps = empresas_service.listar(db, atual)
        if not emps:
            return RespostaChat("🏢 Nenhuma empresa cadastrada no sistema.")
        nomes = "\n".join(
            f"- **{e.nome}** ({e.setor or ''}) — {e.cidade or ''}/{e.estado or ''}" for e in emps
        )
        return RespostaChat(f"🏢 **{len(emps)} empresa(s) cadastrada(s):**\n\n{nomes}")

    # RESUMO GERAL
    if _tem(q, "resumo", "relatório", "relatorio", "geral", "estatística", "estatistica", "estatísticas",
            "estatisticas", "dashboard", "dados", "números", "numeros", "informações", "informacoes",
            "quanto tem", "quantos tem", "me mostra tudo", "visão geral", "visao geral",
            "o que tem no sistema", "o que temos"):
        abertas = _vagas(db, atual, status=StatusVagaEnum.aberta)
        encerradas = _vagas(db, atual, status=StatusVagaEnum.encerrada)
        cands = candidaturas_service.listar(db, atual)
        emps = empresas_service.listar(db, atual)
        contagem = Counter(c.status.value for c in cands)
        pessoas = ""
        if permissoes.eh_gestor(atual):
            pessoas = f"- 👤 Candidatos: **{len(candidatos_service.listar(db, atual))}**\n"
        return RespostaChat(
            f"📊 **Resumo geral do sistema:**\n\n"
            f"**Vagas**\n"
            f"- 📋 Abertas: **{len(abertas)}**\n"
            f"- 🔒 Encerradas: **{len(encerradas)}**\n\n"
            f"**Pessoas**\n"
            f"{pessoas}"
            f"- 🏢 Empresas: **{len(emps)}**\n\n"
            f"**Candidaturas ({len(cands)} total)**\n"
            f"- ⏳ Pendentes: **{contagem.get('pendente', 0)}**\n"
            f"- 🔍 Em análise: **{contagem.get('em_analise', 0)}**\n"
            f"- ✅ Aprovadas: **{contagem.get('aprovado', 0)}**\n"
            f"- ❌ Reprovadas: **{contagem.get('reprovado', 0)}**"
        )

    return RespostaChat(TEXTO_NAO_ENTENDI)
