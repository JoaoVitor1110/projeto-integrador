from datetime import date
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field
from app.models import ModalidadeEnum, TipoContratoEnum, PublicoAlvoEnum, StatusVagaEnum, NivelRequisitoEnum, StatusCandidaturaEnum

# Empresa
class EmpresaCreate(BaseModel):
    nome: str
    cnpj: Optional[str] = None
    setor: str
    descricao: Optional[str] = None
    cidade: str
    estado: str

class EmpresaResponse(EmpresaCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int

# Usuario (resumido, para embed em VagaResponse)
class UsuarioResumo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    nome: str
    email: str

# Beneficio
class BeneficioCreate(BaseModel):
    nome: str
    descricao: Optional[str] = None

class BeneficioResponse(BeneficioCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int

# Requisito
class RequisitoCreate(BaseModel):
    descricao: str
    nivel: NivelRequisitoEnum

class RequisitoResponse(RequisitoCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int

# Vaga
class VagaCreate(BaseModel):
    titulo: str
    local: str
    descricao: Optional[str] = None
    salario: Optional[float] = None
    modalidade: ModalidadeEnum
    horario: Optional[str] = None
    tipo_contrato: TipoContratoEnum
    publico_alvo: PublicoAlvoEnum = PublicoAlvoEnum.ambos
    vaga_pcd: bool = False
    status: StatusVagaEnum = StatusVagaEnum.aberta
    data_publicacao: Optional[date] = None
    data_abertura: Optional[date] = None
    data_fechamento: Optional[date] = None
    quantidade_vagas: int = 1
    empresa_id: int
    beneficios_nomes: List[str] = []
    requisitos_lista: List[dict] = []
    recrutador_id: Optional[int] = None

class VagaResponse(VagaCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    empresa: EmpresaResponse
    recrutador: Optional[UsuarioResumo] = None
    beneficios: List[BeneficioResponse] = []
    requisitos: List[RequisitoResponse] = []

# Candidato
class CandidatoCreate(BaseModel):
    nome: str
    email: str
    telefone: Optional[str] = None
    cidade: Optional[str] = None
    estado: Optional[str] = None
    data_nascimento: Optional[date] = None

class CandidatoResponse(CandidatoCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    curriculo_path: Optional[str] = None  # nome do arquivo/blob; o download é por GET /candidatos/{id}/curriculo
    usuario_id: Optional[int] = None      # conta vinculada (nulo se cadastrado pelo admin)

# Candidatura
class CandidaturaCreate(BaseModel):
    candidato_id: int
    vaga_id: int
    data_candidatura: Optional[date] = None
    status: StatusCandidaturaEnum = StatusCandidaturaEnum.pendente

class CandidaturaResponse(CandidaturaCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    candidato: CandidatoResponse
    vaga: VagaResponse


# Dashboard (GET /dashboard/resumo)
class DashboardFiltros(BaseModel):
    recrutador_id: Optional[int] = None
    status: Optional[StatusVagaEnum] = None
    modalidade: Optional[ModalidadeEnum] = None
    empresa_id: Optional[int] = None

class DashboardKpis(BaseModel):
    total_vagas: int
    vagas_abertas: int
    vagas_encerradas: int
    posicoes_disponiveis: int
    vagas_pcd: int
    sem_recrutador: int
    abertas_mais_30_dias: int

class DashboardCandidaturas(BaseModel):
    total: int
    pendente: int
    em_analise: int
    aprovado: int
    reprovado: int

class DashboardContagem(BaseModel):
    chave: str
    quantidade: int

class DashboardRecrutador(BaseModel):
    recrutador_id: Optional[int] = None
    nome: str
    quantidade: int

class DashboardEmpresa(BaseModel):
    empresa_id: int
    nome: str
    quantidade: int

class DashboardSetor(BaseModel):
    setor: str
    media: float
    quantidade: int

class DashboardVagaAtraso(BaseModel):
    id: int
    titulo: str
    empresa: str
    modalidade: str
    dias_aberta: int
    recrutador: Optional[str] = None

class DashboardMaisVagas(BaseModel):
    nome: str
    quantidade: int

class DashboardClientes(BaseModel):
    ativos: int
    mais_vagas: Optional[DashboardMaisVagas] = None
    sem_retorno: int

class DashboardResumo(BaseModel):
    filtros: DashboardFiltros
    kpis: DashboardKpis
    candidaturas: DashboardCandidaturas
    por_recrutador: List[DashboardRecrutador]
    por_modalidade: List[DashboardContagem]
    por_contrato: List[DashboardContagem]
    por_empresa: List[DashboardEmpresa]
    salario_medio_por_setor: List[DashboardSetor]
    vagas_em_atraso: List[DashboardVagaAtraso]
    clientes: DashboardClientes


# Chat (POST /chat)
class ChatPergunta(BaseModel):
    mensagem: str = Field(min_length=1, max_length=1000)

class ChatResposta(BaseModel):
    resposta: str                      # texto em Markdown
    vagas: List[VagaResponse] = []     # até 10 vagas para os cards clicáveis
