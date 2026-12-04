# Agência de Empregos

> Sistema web para gestão de vagas, empresas, candidatos e candidaturas — Projeto Integrador UC6 (SENAC Lapa Tito)

![Python](https://img.shields.io/badge/Python-3.11+-blue?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![Azure](https://img.shields.io/badge/Microsoft_Azure-0078D4?logo=microsoftazure&logoColor=white)

---

## Status do projeto

| Versão | Situação | Onde roda |
|---|---|---|
| **v2** (esta) | Backend pronto e testado (86 testes); frontend React em construção; implantação na Azure em andamento | Azure (Static Web Apps, App Service, PostgreSQL, Blob Storage) |
| **v1** (legado, commit `7f2f53d`) | No ar até a v2 ficar pronta | Streamlit Cloud + Hostinger/EasyPanel |

**v1 no ar:** [projeto-integrador-senac.streamlit.app](https://projeto-integrador-senac.streamlit.app) ·
API v1: [api.alvesmotionlab.com.br/docs](https://api.alvesmotionlab.com.br/docs)

> Os links da v2 na Azure entram aqui assim que os serviços forem criados (ver [`docs/azure-passo-a-passo.md`](docs/azure-passo-a-passo.md)).

---

## Sobre o Projeto

A **Agência de Empregos** conecta empresas, recrutadoras e candidatos. O sistema permite publicar e gerenciar vagas
com benefícios e requisitos, atribuir vagas a recrutadoras, acompanhar candidaturas, enviar currículos, consultar um
**dashboard** e conversar com um **assistente** que responde perguntas sobre os dados.

Desenvolvido como **Projeto Integrador da UC6** do Curso Técnico em Inteligência Artificial do SENAC Lapa Tito.
A **v2** migra o sistema para a **Microsoft Azure**, reorganiza o backend em camadas, corrige as permissões de acesso a
dados pessoais (LGPD) e troca o frontend Streamlit por **React**. A fase seguinte traz um chatbot com IA
(**Azure OpenAI + RAG + LangChain**) e um dashboard com visões de diretoria e operacional.

---

## Funcionalidades

| Perfil | O que pode fazer |
|---|---|
| **Admin** | Gerencia usuários, empresas, candidatos e vagas; atribui vagas a recrutadoras; vê o dashboard completo; baixa qualquer currículo. |
| **Recrutador** | Cadastra e edita vagas (benefícios e requisitos); vê candidatos e candidaturas **das vagas dele**; atualiza status; baixa currículos dos inscritos nas vagas dele; dashboard das suas vagas. |
| **Candidato** (perfil `visualizador`) | Vê vagas com filtros; se candidata; acompanha **as próprias** candidaturas; edita o próprio cadastro e envia currículo (PDF/DOCX, até 10 MB). |

### Destaques da v2

- **Permissões corrigidas (LGPD):** todo endpoint exige login; cada perfil só enxerga o que pode; o candidato é ligado à
  conta pelo banco (`candidatos.usuario_id`), não mais por e-mail no navegador.
- **Camada de serviços** (`backend/app/services/`): regras de negócio e permissões num só lugar, reaproveitadas pela API,
  pelo dashboard e pelo chat.
- **PostgreSQL + Alembic:** migrações versionadas que rodam sozinhas na subida, num banco novo ou no SQLite herdado da v1.
- **Currículos no Azure Blob Storage** (ou disco local, sem configuração).
- **`POST /chat`** e **`GET /dashboard/resumo`**: o assistente e os números do dashboard saíram da tela e foram para o backend.
- Correções: `PUT /vagas` não apaga mais o recrutador; excluir vaga/candidato com candidaturas não dá mais erro 500.

---

## Arquitetura

```
                       GitHub (branch main)
           push ─────────────┬───────────────────────┐
                             │ GitHub Actions        │ GitHub Actions
                             ▼                       ▼
  Navegador ──HTTPS──► Azure Static Web Apps   Azure App Service (Linux, Python 3.11)
                       (React + Vite)          FastAPI · Gunicorn + Uvicorn
                              │                       │
                              └── REST + token JWT ──►├──► Azure Database for PostgreSQL
                                                      │    (Flexible Server + pgvector)
                                                      ├──► Azure Blob Storage (currículos)
                                                      └──► Azure OpenAI (fase do chatbot)
```

Dentro do backend, cada pedido segue sempre o mesmo caminho:

```
routers/ (recebe o HTTP) → auth.py (quem é?) → services/ (regras + permissoes.py) → models.py → PostgreSQL
                                                                     └──────────→ storage.py → Blob Storage
```

Detalhes em [`docs/arquitetura.md`](docs/arquitetura.md). Explicação para leigos em
[`docs/Agencia_Empregos_v2_Guia_Leigo.docx`](docs/Agencia_Empregos_v2_Guia_Leigo.docx).

---

## Tecnologias

| Camada | Tecnologia | Função |
|---|---|---|
| **Frontend** | React 19 + Vite, Tailwind CSS, shadcn/ui, Cult UI, Motion | Interface com animações e transições |
| **Backend** | FastAPI + Gunicorn/Uvicorn | API REST com camada de serviços |
| **Banco de dados** | PostgreSQL 16 (Azure) / SQLite (dev) + SQLAlchemy + Alembic | Dados e migrações |
| **Arquivos** | Azure Blob Storage / disco local | Currículos |
| **Autenticação** | JWT (python-jose) + bcrypt | Login e perfis |
| **IA (próxima fase)** | Azure OpenAI (`gpt-4o-mini`, `text-embedding-3-small`) + pgvector + LangChain | Chatbot com RAG |
| **Hospedagem** | Azure Static Web Apps + Azure App Service | Frontend e backend |
| **Versionamento / CI** | Git + GitHub + GitHub Actions | Código e deploy automático |

---

## Estrutura do Projeto

```
projeto-integrador/
├── CLAUDE.md                     # Instruções do projeto (fluxo de trabalho, regras)
├── README.md
├── DOCUMENTACAO.md               # Documento acadêmico (ABNT)
├── docs/
│   ├── arquitetura.md            # Arquitetura técnica
│   ├── api.md                    # Todos os endpoints e mudanças de contrato
│   ├── azure-passo-a-passo.md    # Guia para leigo de cada serviço Azure
│   ├── Agencia_Empregos_v2_Guia_Leigo.docx  # Sistema e arquitetura explicados para leigos
│   └── superpowers/              # Design, planos e handoffs da v2
├── backend/
│   ├── app/
│   │   ├── main.py               # Liga a API, CORS, migrações + seeds na subida, routers
│   │   ├── database.py           # Conexão (PostgreSQL via DATABASE_URL ou SQLite)
│   │   ├── models.py             # Tabelas (SQLAlchemy)
│   │   ├── schemas.py            # Formatos de entrada e saída (Pydantic)
│   │   ├── auth.py               # JWT, senha, usuário atual
│   │   ├── migracoes.py          # alembic upgrade head com trava entre workers
│   │   ├── seeds.py              # Dados iniciais idempotentes
│   │   ├── storage.py            # Currículos: Azure Blob ou disco local
│   │   ├── routers/              # auth, vagas, empresas, candidatos, candidaturas, dashboard, chat
│   │   └── services/             # *_service.py + permissoes.py (regras por perfil) + erros.py
│   ├── alembic/versions/         # Histórico de mudanças do banco
│   ├── tests/                    # 86 testes (pytest)
│   ├── gunicorn.conf.py          # Configuração de produção
│   └── requirements.txt
├── frontend/                     # React + Vite (em construção)
└── streamlit_app.py              # Frontend da v1 (referência até o React ficar pronto)
```

---

## Como Rodar Localmente

### Pré-requisitos
- Python 3.11+, Node.js 20+, Git

### Backend

```bash
git clone https://github.com/joaovitor1110/projeto-integrador.git
cd projeto-integrador/backend
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
export SECRET_KEY="gere-uma-chave-segura-aqui"
export ADMIN_EMAIL="admin@exemplo.com"
export ADMIN_SENHA="SuaSenhaForte!"
uvicorn app.main:app --reload --port 8000
```

Sem `DATABASE_URL`, usa SQLite e cria/popula o banco na primeira execução. API em `http://localhost:8000`, documentação
interativa em `http://localhost:8000/docs`.

**Testes:**

```bash
cd backend && SECRET_KEY=teste python -m pytest -q
```

(Opcional: `TEST_POSTGRES_URL=postgresql+psycopg2://...` roda também o teste de migração no PostgreSQL.)

### Frontend (React)

```bash
cd frontend
npm install
echo "VITE_API_URL=http://localhost:8000" > .env
npm run dev
```

### Frontend da v1 (Streamlit, legado)

```bash
pip install -r requirements.txt
mkdir -p .streamlit && echo 'API_URL = "http://localhost:8000"' > .streamlit/secrets.toml
streamlit run streamlit_app.py
```

---

## Implantação na Azure

Passo a passo completo para leigo: [`docs/azure-passo-a-passo.md`](docs/azure-passo-a-passo.md).

**App Service — Startup Command:**

```
gunicorn -w 2 -k uvicorn.workers.UvicornWorker app.main:app --bind 0.0.0.0:8000
```

`backend/gunicorn.conf.py` é lido automaticamente (timeout de 120 s, logs no Log stream). As migrações rodam sozinhas na
subida; não é preciso rodar `alembic` à mão. No PostgreSQL, libere a extensão `VECTOR` em
*Server parameters → azure.extensions*.

---

## Variáveis de Ambiente

### Backend (App Service → Configuration)

| Variável | Obrigatória | Descrição |
|---|---|---|
| `SECRET_KEY` | Sim | Chave JWT — string aleatória longa |
| `ADMIN_EMAIL` | Sim | E-mail do admin criado na primeira inicialização |
| `ADMIN_SENHA` | Sim | Senha do admin (mín. 8 caracteres) |
| `ADMIN_NOME` | Não | Nome do admin (padrão: `Admin`) |
| `EXTRA_ADMIN_EMAIL` | Não | E-mail de um admin extra criado a cada boot (idempotente) |
| `EXTRA_ADMIN_SENHA` | Não | Senha do admin extra |
| `EXTRA_ADMIN_NOME` | Não | Nome do admin extra (padrão: `Admin Extra`) |
| `CORS_ORIGINS` | Não | Origens permitidas separadas por vírgula |
| `AZURE_STORAGE_CONNECTION_STRING` | Não | Se definida, currículos vão para o Azure Blob Storage; sem ela, disco local |
| `AZURE_STORAGE_CONTAINER` | Não | Container dos currículos (padrão `curriculos`, privado) |
| `UPLOAD_DIR` | Não | Pasta dos currículos no modo disco local (padrão `backend/uploads/curriculos`) |
| `DATABASE_URL` | Não | Banco de dados. Sem ela, usa SQLite (`sqlite:///./agencia_empregos.db`). Na Azure: `postgresql+psycopg2://usuario:senha@servidor.postgres.database.azure.com:5432/agencia?sslmode=require` (também aceita `postgres://...`) |
| `SCM_DO_BUILD_DURING_DEPLOYMENT` | Na Azure | `true` — faz o App Service instalar o `requirements.txt` no deploy |
| `GUNICORN_TIMEOUT` | Não | Timeout dos workers em segundos (padrão 120) |

> **Senha do PostgreSQL com caracteres especiais** (`@ : / # ? %`) precisa ir codificada na `DATABASE_URL`
> (ex.: `@` vira `%40`).

> **Contas de demonstração (recrutadoras):** na primeira inicialização, 9 contas de recrutadora são criadas com senhas
> aleatórias impressas **uma única vez** no log (Log stream na Azure). São só para demonstração.

### Frontend (Static Web Apps / GitHub Actions)

| Variável | Descrição |
|---|---|
| `VITE_API_URL` | URL do backend no App Service (ex.: `https://<seu-app>.azurewebsites.net`) |

---

## Banco de Dados

### Diagrama de relacionamentos

```
USUARIOS ◄──── recrutador_id ────┐
                                  │
EMPRESAS ──── 1:N ───► VAGAS ────┘
                         │ N:N ──► BENEFICIOS
                         │ N:N ──► REQUISITOS
                         │ 1:N
CANDIDATOS ──── CANDIDATURAS
(curriculo_path, usuario_id → USUARIOS)
```

### Tabelas principais

| Tabela | Descrição |
|---|---|
| `usuarios` | Contas de acesso (admin, recrutador, visualizador) |
| `empresas` | Empresas cadastradas no sistema |
| `vagas` | Oportunidades de emprego (inclui `recrutador_id` FK) |
| `candidatos` | Perfis de candidatos (inclui `curriculo_path` e `usuario_id`, que liga o candidato à conta de login) |
| `candidaturas` | Inscrições de candidatos em vagas |
| `beneficios` | Benefícios vinculados às vagas (N:N via `vaga_beneficio`) |
| `requisitos` | Requisitos obrigatórios e desejáveis (N:N via `vaga_requisito`) |

### Auto-seed e migrações

Na inicialização (evento *lifespan* do FastAPI, uma vez por processo) o backend executa em ordem, protegido por uma
trava para que vários workers do Gunicorn não façam isso ao mesmo tempo:

1. `alembic upgrade head` (`app/migracoes.py`) — cria ou atualiza o esquema. As migrações são idempotentes: funcionam
   num banco vazio (SQLite ou PostgreSQL) e num banco SQLite que já existia na v1 (antes era `create_all()` + `_migrate()`).
2. `_seed_admin()` — cria o admin via variáveis de ambiente (apenas se `usuarios` vazio)
3. `_seed_usuarios_fixos()` — garante usuários fixos por email (idempotente a cada redeploy)
4. `_seed_dados()` — popula dados iniciais se `empresas` estiver vazio

Para migrar manualmente: `cd backend && python -m app.migracoes` (ou `alembic upgrade head`).

---

## Endpoints da API

| Método | Rota | Descrição | Auth |
|---|---|---|---|
| GET | `/` | Verificação de saúde | Não |
| POST | `/auth/registro` | Auto-cadastro (cria conta + candidato vinculado) | Não |
| POST | `/auth/login` | Login — retorna JWT (form: `username` + `password`) | Não |
| GET | `/auth/me` | Dados do usuário logado | Sim |
| GET/POST | `/auth/usuarios` | Listar / criar usuários | Admin |
| DELETE | `/auth/usuarios/{id}` | Excluir usuário | Admin |
| GET | `/auth/recrutadores` | Listar admins e recrutadores | Sim |
| GET/POST | `/vagas/` | Listar (com filtros) / criar vagas | Sim / Recrutador+ |
| GET/PUT/DELETE | `/vagas/{id}` | Detalhe / editar / excluir vaga | Sim / Recrutador+ |
| PATCH | `/vagas/{id}/recrutador` | Atribuir / reatribuir recrutador | Recrutador+ |
| GET/POST | `/empresas/` | Listar / criar empresas | Sim / Recrutador+ |
| GET/PUT/DELETE | `/empresas/{id}` | Detalhe / editar / excluir empresa (cascade) | Sim / Recrutador+ |
| GET/POST | `/candidatos/` | Listar (filtrado por perfil) / criar candidatos | Sim |
| GET/PUT | `/candidatos/me` | Cadastro do candidato logado | Sim |
| GET/PUT/DELETE | `/candidatos/{id}` | Detalhe / editar / excluir candidato | Por perfil / Admin ou dono / Admin |
| POST | `/candidatos/{id}/curriculo` | Upload de currículo (PDF/DOCX, até 10 MB) | Admin ou dono |
| GET | `/candidatos/{id}/curriculo` | Download do currículo | Admin, dono ou recrutador da vaga |
| GET/POST | `/candidaturas/` | Listar (filtrado por perfil) / criar candidaturas | Sim |
| PUT | `/candidaturas/{id}/status` | Atualizar status | Admin ou recrutador da vaga |
| POST | `/chat` | Assistente por palavras-chave (`{"mensagem"}` → `{"resposta", "vagas"}`) | Sim (respostas filtradas por perfil) |
| GET | `/dashboard/resumo` | KPIs e agregados do dashboard (filtros: `recrutador_id`, `status`, `modalidade`, `empresa_id`) | Admin / Recrutador (só as dele) |

**Permissões (v2, LGPD):** o candidato vê só os próprios dados; o recrutador vê candidatos e candidaturas das vagas
dele; o admin vê tudo. Detalhes e mudanças de contrato em [`docs/api.md`](docs/api.md).

**Filtros disponíveis em `GET /vagas/`:** `modalidade`, `tipo_contrato`, `vaga_pcd`, `status`, `recrutador_id`

---

## Assistente por Palavras-Chave

O assistente integrado ao chat responde perguntas em linguagem natural sem depender de IA externa. Ele identifica a intenção pelo texto digitado e consulta a API em tempo real.

Na v2 a lógica foi movida do Streamlit para o backend: `POST /chat` (`{"mensagem"}` → `{"resposta", "vagas"}`), em `backend/app/services/chat_service.py`. Ele usa a mesma camada de serviços da API, então respeita as permissões de cada perfil (o candidato não vê dados de outros candidatos).

### Botões de atalho

| Botão | O que faz |
|---|---|
| Vagas abertas | Lista todas as vagas com status aberta |
| Vagas remotas | Filtra vagas com modalidade remoto |
| Vagas híbridas | Filtra vagas com modalidade híbrido |
| Vagas PcD | Filtra vagas inclusivas para pessoas com deficiência |
| Vagas CLT | Filtra vagas com contrato CLT |
| Vagas de estágio | Filtra vagas de estágio |
| Candidaturas | Mostra resumo das candidaturas por status |
| Empresas | Lista as empresas cadastradas |
| Resumo geral | Exibe estatísticas completas do sistema |

### Palavras-chave reconhecidas (exemplos)

| Intenção | Exemplos de frase |
|---|---|
| Vagas abertas | "tem vaga", "ver vagas", "oportunidades" |
| Remoto | "home office", "trabalhar de casa", "a distância" |
| PcD | "deficiência", "inclusão", "portador" |
| Candidaturas aprovadas | "aprovei", "fui aprovado", "quais aprovadas" |
| Empresas | "quais empresas", "lista de clientes" |

Os resultados de vagas aparecem como **cards clicáveis** com botão "Ver vaga" que abre o detalhe direto na tela de vagas.

---

## Versão 1 (legado)

A v1 (commit `7f2f53d`) usava Streamlit no Streamlit Cloud e o backend com SQLite num container Docker na Hostinger
(EasyPanel), com domínio `api.alvesmotionlab.com.br`. Ela continua no ar até a v2 ficar pronta. Atenção: push na `main`
também redeploya a v1.

---

## Equipe

João Vitor dos Santos Alves [![LinkedIn](https://img.shields.io/badge/LinkedIn-000000?style=for-the-badge&logo=data:image/svg+xml;base64,PHN2ZyByb2xlPSJpbWciIHZpZXdCb3g9IjAgMCAyNCAyNCIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48cGF0aCBmaWxsPSJ3aGl0ZSIgZD0iTTIwLjQ0NyAyMC40NTJoLTMuNTU0di01LjU2OWMwLTEuMzI4LS4wMjctMy4wMzctMS44NTItMy4wMzctMS44NTMgMC0yLjEzNiAxLjQ0NS0yLjEzNiAyLjkzOXY1LjY2N0g5LjM1MVY5aDMuNDE0djEuNTYxaC4wNDZjLjQ3Ny0uOSAxLjYzNy0xLjg1IDMuMzctMS44NSAzLjYwMSAwIDQuMjY3IDIuMzcgNC4yNjcgNS40NTV2Ni4yODZ6TTUuMzM3IDcuNDMzYTIuMDYyIDIuMDYyIDAgMCAxLTIuMDYzLTIuMDY1IDIuMDY0IDIuMDY0IDAgMSAxIDIuMDYzIDIuMDY1em0xLjc4MiAxMy4wMTlIMy41NTVWOWgzLjU2NHYxMS40NTJ6TTIyLjIyNSAwSDEuNzcxQy43OTIgMCAwIC43NzQgMCAxLjcyOXYyMC41NDJDMCAyMy4yMjcuNzkyIDI0IDEuNzcxIDI0aDIwLjQ1MUMyMy4yIDI0IDI0IDIzLjIyNyAyNCAyMi4yNzFWMS43MjlDMjQgLjc3NCAyMy4yIDAgMjIuMjIyIDBoLjAwM3oiLz48L3N2Zz4=)](https://linkedin.com/in/jvs-alves) [![GitHub](https://img.shields.io/badge/Github-000000?style=for-the-badge&logo=github&logoColor=white)](https://github.com/JoaoVitor1110)

João Paulo Pereira da Silva [![LinkedIn](https://img.shields.io/badge/LinkedIn-000000?style=for-the-badge&logo=data:image/svg+xml;base64,PHN2ZyByb2xlPSJpbWciIHZpZXdCb3g9IjAgMCAyNCAyNCIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48cGF0aCBmaWxsPSJ3aGl0ZSIgZD0iTTIwLjQ0NyAyMC40NTJoLTMuNTU0di01LjU2OWMwLTEuMzI4LS4wMjctMy4wMzctMS44NTItMy4wMzctMS44NTMgMC0yLjEzNiAxLjQ0NS0yLjEzNiAyLjkzOXY1LjY2N0g5LjM1MVY5aDMuNDE0djEuNTYxaC4wNDZjLjQ3Ny0uOSAxLjYzNy0xLjg1IDMuMzctMS44NSAzLjYwMSAwIDQuMjY3IDIuMzcgNC4yNjcgNS40NTV2Ni4yODZ6TTUuMzM3IDcuNDMzYTIuMDYyIDIuMDYyIDAgMCAxLTIuMDYzLTIuMDY1IDIuMDY0IDIuMDY0IDAgMSAxIDIuMDYzIDIuMDY1em0xLjc4MiAxMy4wMTlIMy41NTVWOWgzLjU2NHYxMS40NTJ6TTIyLjIyNSAwSDEuNzcxQy43OTIgMCAwIC43NzQgMCAxLjcyOXYyMC41NDJDMCAyMy4yMjcuNzkyIDI0IDEuNzcxIDI0aDIwLjQ1MUMyMy4yIDI0IDI0IDIzLjIyNyAyNCAyMi4yNzFWMS43MjlDMjQgLjc3NCAyMy4yIDAgMjIuMjIyIDBoLjAwM3oiLz48L3N2Zz4=)](https://linkedin.com/in/joao-paulo-pereira-silva-03bb53100)

**Orientador:** Prof. Vitor de Souza Batista
