# 🏗️ Arquitetura do Sistema

## Visão Geral

### v2 — Microsoft Azure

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

Dentro do backend: `routers/` → `auth.py` → `services/` (regras + `permissoes.py`) → `models.py` → PostgreSQL;
currículos via `storage.py` → Blob Storage. Explicação para leigos em `docs/Agencia_Empregos_v2_Guia_Leigo.docx`.

### v1 (legado, commit `7f2f53d`)

Streamlit Cloud (`streamlit_app.py`) → API FastAPI num container Docker na Hostinger/EasyPanel, com SQLite e currículos
no disco do container.

---

## Backend (FastAPI)

### Ponto de entrada — `main.py`

Na v2 nada roda na importação do módulo. No evento *lifespan* do FastAPI (uma vez por processo, antes de aceitar
requisições), `inicializar_banco()` executa, dentro de uma trava (`app/migracoes.py::trava_de_inicializacao`):

1. `aplicar_migracoes()` — `alembic upgrade head` (substitui o antigo `create_all()` + `_migrate()` da v1)
2. `rodar_seeds()` (`app/seeds.py`): `_seed_admin()`, `_seed_usuarios_fixos()`, `_seed_dados()` — idempotentes

Depois registra os middlewares (CORS com métodos GET/POST/PUT/PATCH/DELETE/OPTIONS) e inclui os routers.

A trava evita que os workers do Gunicorn migrem/semeiem ao mesmo tempo: no PostgreSQL usa `pg_advisory_lock`; no
SQLite, `flock` num arquivo `<banco>.lock` (no Windows, onde não existe `flock`, roda sem trava — dev usa um processo só).

### Banco de dados — `database.py`

- `DATABASE_URL` definida → usa esse banco (PostgreSQL em produção). `postgres://` e `postgresql://` são convertidos
  para `postgresql+psycopg2://`. No Postgres o engine usa `pool_pre_ping` (a Azure fecha conexões ociosas).
- Sem `DATABASE_URL` → SQLite em `./agencia_empregos.db` (desenvolvimento, v1 na Hostinger e testes).

### Routers (camada HTTP, fina)

| Arquivo | Prefixo | Responsabilidade |
|---|---|---|
| `routers/auth.py` | `/auth` | Login, registro, CRUD de usuários, listagem de recrutadores |
| `routers/vagas.py` | `/vagas` | CRUD de vagas, atribuição de recrutador, filtros |
| `routers/empresas.py` | `/empresas` | CRUD de empresas |
| `routers/candidatos.py` | `/candidatos` | CRUD de candidatos, `/candidatos/me`, upload/download de currículo |
| `routers/candidaturas.py` | `/candidaturas` | CRUD de candidaturas, atualização de status |
| `routers/dashboard.py` | `/dashboard` | `GET /dashboard/resumo` (KPIs e agregados, por perfil) |
| `routers/chat.py` | `/chat` | `POST /chat` (assistente) |

Os routers só leem a requisição, pegam o usuário logado (`Depends(get_usuario_atual)`) e chamam um serviço.

### Camada de serviços — `app/services/` (v2)

Toda regra de negócio e de permissão fica aqui. Cada função recebe a sessão do banco e o **usuário atual**, por
exemplo `vagas_service.listar(db, usuario, filtros)` ou `candidatos_service.obter(db, usuario, id)`. Motivo: na Fase 3
as ferramentas do LangChain vão chamar essas mesmas funções e herdar as mesmas permissões — a autorização é sempre
código, nunca a LLM.

| Arquivo | Conteúdo |
|---|---|
| `services/erros.py` | `NaoEncontrado` (404), `SemPermissao` (403), `RequisicaoInvalida` (400), `NaoAutenticado` (401) — sem depender do FastAPI; o `main.py` converte em `{"detail": ...}` |
| `services/permissoes.py` | quem vê o quê: `filtrar_candidatos`, `filtrar_candidaturas`, `pode_ver_candidato`, `gerencia_vaga`, `candidato_do_usuario` |
| `services/usuarios_service.py` | registro (cria candidato vinculado), login, CRUD de usuários |
| `services/empresas_service.py` | CRUD de empresas (exclusão em cascata) |
| `services/vagas_service.py` | filtros, CRUD, atribuição de recrutador, benefícios/requisitos |
| `services/candidatos_service.py` | cadastro, "meu cadastro", currículo (usa `app/storage.py`) |
| `services/candidaturas_service.py` | inscrição e status |
| `services/dashboard_service.py` | agregados do `GET /dashboard/resumo` (antes calculados no Streamlit) |
| `services/chat_service.py` | assistente por palavras-chave do `POST /chat` (porta de `_responder_chatbot`), usando os outros serviços |

**Regras de perfil (LGPD — design, seção 6, item 9):**

| | admin | recrutador | visualizador (candidato) |
|---|---|---|---|
| Vagas e empresas | lê e escreve | lê e escreve | só lê |
| Candidatos | todos | inscritos nas vagas dele (só leitura) | só o próprio (lê e edita, sem trocar e-mail) |
| Currículo | envia e baixa | baixa dos inscritos nas vagas dele | envia e baixa o próprio |
| Candidaturas | todas | das vagas dele; muda status delas | as próprias; cria só para si, sempre `pendente` |
| Usuários | gerencia | — | — |

O vínculo candidato ↔ conta é a coluna `candidatos.usuario_id` (antes o Streamlit comparava e-mails no navegador).

### Modelos ORM — `models.py`

```
Usuario
  ├── id, nome, email, senha_hash, perfil

Empresa
  ├── id, nome, cnpj (opcional), setor, descricao, cidade, estado
  └── vagas (1:N)

Vaga
  ├── id, titulo, local, descricao, salario
  ├── modalidade, horario, tipo_contrato, publico_alvo
  ├── vaga_pcd, status, data_publicacao, data_abertura, data_fechamento
  ├── quantidade_vagas
  ├── empresa_id (FK → Empresa)
  ├── recrutador_id (FK → Usuario, nullable)
  ├── beneficios (N:N via vaga_beneficio)
  ├── requisitos (N:N via vaga_requisito)
  └── candidaturas (1:N)

Beneficio
  ├── id, nome, descricao
  └── vagas (N:N)

Requisito
  ├── id, descricao, nivel (obrigatorio | desejavel)
  └── vagas (N:N)

Candidato
  ├── id, nome, email, telefone, cidade, estado, data_nascimento
  ├── curriculo_path (nome do arquivo/blob do currículo, nullable)
  ├── usuario_id (FK → Usuario, única, nullable — conta de login do candidato)
  └── candidaturas (1:N)

Candidatura
  ├── id, candidato_id, vaga_id, data_candidatura
  └── status (pendente | em_analise | aprovado | reprovado)
```

### Armazenamento de currículos — `app/storage.py` (v2)

Interface com três operações — `salvar(nome, dados, content_type)`, `baixar(nome)`, `remover(nome)` — e duas
implementações, escolhidas pelas variáveis de ambiente:

| Situação | Implementação | Onde fica o arquivo |
|---|---|---|
| `AZURE_STORAGE_CONNECTION_STRING` definida | `ArmazenamentoBlob` | Azure Blob Storage, container `AZURE_STORAGE_CONTAINER` (padrão `curriculos`, privado; criado se não existir) |
| sem a variável (dev, testes, v1 na Hostinger) | `ArmazenamentoLocal` | pasta `UPLOAD_DIR` (padrão `backend/uploads/curriculos` = `/app/uploads/curriculos` no Docker, como na v1) |

- `candidatos.curriculo_path` guarda só o **nome** (`candidato_{id}_{uuid8}{ext}`). Registros da v1 têm o caminho
  absoluto; o disco local usa só o nome final, então continuam funcionando (e `..` não sai da pasta).
- Tipos aceitos: PDF, DOCX e DOC, até 10 MB. Novo upload apaga o arquivo anterior.
- Download sempre pelo backend (`GET /candidatos/{id}/curriculo`), que confere login e perfil antes de ler o arquivo.
- Nos testes, `get_armazenamento` é trocado por uma pasta temporária (`app.dependency_overrides`).

---

## Frontend (Streamlit)

### Estrutura de telas

```
streamlit_app.py
├── tela_login()              — login e cadastro
├── _navbar()                 — barra de navegação superior
│
├── tela_painel()             — listagem de vagas com filtros e cards
│   └── _form_nova_vaga()     — formulário de criação de vaga (com seleção de recrutador)
│
├── tela_detalhe(id)          — detalhe da vaga
│   ├── candidaturas inscritas com botão de currículo (para recrutador/admin)
│   ├── atribuição de recrutador responsável
│   └── candidatura própria (para visualizador)
│
├── tela_dashboard()          — KPIs (vagas + candidaturas), filtros, gráficos,
│                               métricas de clientes, tabela de vagas em atraso
│
├── tela_empresas()           — métricas de clientes (KPIs + tabela de gestão) + CRUD
├── tela_candidatos()         — listagem de candidatos com botão de download de currículo
├── tela_usuarios()           — CRUD de usuários (admin)
├── tela_candidaturas()       — perfil do candidato, upload de currículo e candidaturas
└── tela_assistente()         — chat com IA Gemini
```

### Fluxo de estado de sessão

```python
st.session_state.token         # JWT retornado pelo login
st.session_state.usuario       # dict com id, nome, email, perfil
st.session_state.pagina        # tela ativa (vagas, dashboard, empresas, ...)
st.session_state.vaga_aberta   # ID da vaga em detalhe
st.session_state.vaga_editar   # ID da vaga sendo editada
```

### Helpers de API

| Função | Método HTTP |
|---|---|
| `api_get(path, params)` | GET |
| `api_post(path, json, form)` | POST |
| `api_put(path, json)` | PUT |
| `api_patch(path, json)` | PATCH |
| `api_delete(path)` | DELETE |
| `api_upload(path, file_bytes, filename, content_type)` | POST multipart/form-data |
| `api_download_bytes(path)` | GET → (bytes, content_type, filename) |

Todas injetam `Authorization: Bearer <token>` automaticamente. Erros 401 fazem logout automático.

---

## Banco de Dados

### Arquivo

Em produção: `/app/agencia_empregos.db` (SQLite).  
Em desenvolvimento local: criado na raiz do `backend/` ao iniciar.

### Auto-seed (`_seed_dados()`)

Executa apenas quando `empresas` está vazia. Insere:

- **9 recrutadoras** (perfil `recrutador`, senha `Senha@123`): Juliana, Manu, Mel, Sara, Silvia, Thais, Ully, Yasmin, Yumi
- **43 empresas** reais do backlog (ACRIMET, ALFA ALIMENTOS, AUTOMETAL, GRUPO LUKSCOLOR, INYLBRA, PLASFIL, RASSINI, SPRAYING, ZEPPINI, etc.)
- **12 benefícios** (pool reutilizável): Vale Refeição, Vale Transporte, Plano de Saúde, Plano Odontológico, EPI Completo, Seguro de Vida, Vale Alimentação, Cesta Básica, Adiantamento Salarial, PPR/PLR, Convênio Farmácia, Uniforme
- **112 vagas** do backlog real, com benefícios e requisitos gerados por palavras-chave no título do cargo
- **20 candidatos** fictícios com dados completos
- **Candidaturas** aleatórias (3–6 por candidato, nas primeiras 40 vagas)

### Usuários fixos (`_seed_usuarios_fixos()`)

Roda a cada inicialização. Cria usuários por email se não existirem. Útil para garantir contas de desenvolvimento ou administradores conhecidos mesmo após redeploy.

### Migrações (Alembic)

O esquema é definido **só pelas migrações** em `backend/alembic/versions/` (o `_migrate()` com `ALTER TABLE` em
try/except da v1 foi removido). Cadeia atual:

| Revisão | O que faz |
|---|---|
| `5f222dc0b381`, `063891927353` | históricas (vazias — na v1 o esquema vinha do `create_all()`) |
| `a1b2c3d4e5f6`, `b2c3d4e5f6a7` | colunas de datas/quantidade e `descricao` em `vagas` (agora só adicionam o que falta) |
| `c7e1a2b3d4f5` | **baseline da v1**: cria as tabelas que faltarem; em bancos antigos adiciona `curriculo_path` e `recrutador_id` |
| `d8f2b3c4e5a6` | `candidatos.usuario_id` (FK única → `usuarios`) e vínculo automático pelos e-mails iguais |
| `e9a3c4d5f6b7` | `CREATE EXTENSION IF NOT EXISTS vector` só no PostgreSQL (se o servidor não permitir, vira aviso no log) |

Todas inspecionam o banco antes de criar, por isso o mesmo `upgrade head` serve para um banco vazio e para o SQLite
herdado da v1 (com ou sem tabela `alembic_version`). Os testes em `backend/tests/test_migracoes.py` conferem que, nos
dois casos, o banco final fica igual aos models.

Nova migração: altere `models.py` e rode `cd backend && alembic revision --autogenerate -m "descricao"`; revise o
arquivo gerado (no SQLite o modo *batch* é usado automaticamente).

## Segurança

| Aspecto | Implementação |
|---|---|
| Senhas | bcrypt (passlib) — nunca armazenadas em texto plano |
| Tokens | JWT HS256 com expiração configurável |
| CORS | Lista de origens explícita via `CORS_ORIGINS` ou padrão restrito |
| Credenciais | Exclusivamente via variáveis de ambiente |
| Autorização | Verificação de perfil em cada endpoint sensível |
| Admin único | Proteção contra exclusão do último admin |
| Auto-exclusão | Admin não pode excluir o próprio usuário |
| Currículos | Download só pelo backend, conferindo perfil; Blob privado em produção; UUID no nome evita colisões |
| Dados pessoais (LGPD) | Candidatos/candidaturas filtrados por perfil na camada de serviços; vínculo por `usuario_id` |

---

## Deploy

### Backend — Azure App Service (v2)

- App Service **Linux, Python 3.11**, plano B1; o pacote enviado tem `requirements.txt` e `app/` na raiz (conteúdo da
  pasta `backend/`), e `SCM_DO_BUILD_DURING_DEPLOYMENT=true` faz o App Service instalar as dependências.
- **Startup Command** (Configuration → General settings):

  ```
  gunicorn -w 2 -k uvicorn.workers.UvicornWorker app.main:app --bind 0.0.0.0:8000
  ```

  | Parte | Por quê |
  |---|---|
  | `gunicorn` | gerenciador de processos de produção: reinicia um worker que travar |
  | `-w 2` | 2 processos (o B1 tem 1 vCPU; 2 workers dão folga sem estourar a memória) |
  | `-k uvicorn.workers.UvicornWorker` | cada processo roda o FastAPI (ASGI) com Uvicorn |
  | `app.main:app` | o objeto FastAPI (`app`) dentro de `app/main.py` |
  | `--bind 0.0.0.0:8000` | porta que o App Service espera para apps Python |

  O arquivo `backend/gunicorn.conf.py` (lido automaticamente pelo Gunicorn) completa a configuração: `timeout = 120`
  (tempo para a primeira subida — migrações + seed — sem o worker ser morto; ajustável por `GUNICORN_TIMEOUT`) e logs
  de acesso/erro no **Log stream**.

- Na subida, cada worker roda o *lifespan*: `alembic upgrade head` + seeds, um de cada vez (trava no Postgres). Não é
  preciso rodar `alembic` à mão.
- Variáveis (Configuration → Application settings): `DATABASE_URL`, `SECRET_KEY`, `CORS_ORIGINS`, `ADMIN_EMAIL`,
  `ADMIN_SENHA`, `ADMIN_NOME`, `AZURE_STORAGE_CONNECTION_STRING`, `AZURE_STORAGE_CONTAINER`,
  `SCM_DO_BUILD_DURING_DEPLOYMENT`. Se a senha do Postgres tiver caracteres especiais (`@ : / # ? %`), eles precisam
  ir codificados na URL (ex.: `@` → `%40`).
- Passo a passo no portal: [`docs/azure-passo-a-passo.md`](azure-passo-a-passo.md).

### Compatibilidade com a v1 (Hostinger)

Push na `main` também redeploya a v1 no EasyPanel. Sem as variáveis da Azure o backend usa **SQLite + disco local**
(como antes), e o mesmo `alembic upgrade head` migra o SQLite da v1 sem perder dados. O `Dockerfile` continua com
`uvicorn` (um processo) e não roda mais `alembic` no build.

### Backend — EasyPanel (Hostinger VPS) — v1

1. Cada push na branch `main` pode acionar redeploy automático via webhook do EasyPanel
2. O container executa `uvicorn app.main:app --host 0.0.0.0 --port 8000`
3. O SQLite persiste em `/app/agencia_empregos.db` dentro do container
4. Currículos persistem em `/app/uploads/curriculos/`
5. Variáveis de ambiente configuradas na interface do EasyPanel

### Frontend — Streamlit Cloud

1. Redeploy automático a cada push na branch `main`
2. Secrets configurados em `share.streamlit.io` → Settings → Secrets
3. Não requer build — Streamlit instala `requirements.txt` automaticamente
