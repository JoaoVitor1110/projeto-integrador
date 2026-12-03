# Azure passo a passo — guia para quem nunca usou

Guia para colocar a **Agência de Empregos v2** na Azure clicando no Portal (<https://portal.azure.com>).
Foi escrito para quem está abrindo a Azure pela primeira vez: cada passo explica **o que é**, **por que precisamos**,
**quanto custa (aprox.)**, **onde clicar**, **como saber que deu certo** e os **erros comuns**.

> **Regras de ouro**
>
> 1. **Nunca** escreva senha, chave ou connection string neste arquivo (nem em nenhum arquivo do repositório).
>    Aqui só aparecem *placeholders* como `<SUA_SENHA>`. Os valores reais ficam nas configurações do App Service,
>    nos segredos do GitHub e num gerenciador de senhas seu.
> 2. Tudo vai num único **Resource Group** (`rg-agencia-empregos`) e na **mesma região permitida** pela assinatura.
> 3. O portal muda de vez em quando. Se um botão não estiver exatamente com o nome escrito aqui, procure algo
>    parecido — o guia sempre diz *o que* você está procurando. O portal pode estar em inglês ou português; os
>    menus aparecem como **"Inglês / Português"** (a tradução pode variar um pouco).
> 4. Preços são **aproximados** e mudam por região. Confira sempre na
>    [calculadora de preços](https://azure.microsoft.com/pricing/calculator/) antes de criar algo pago.

---

## Registro do que foi feito

Preencha durante a configuração real (data, passo, o que foi escolhido). **Sem segredos** — nada de senha, chave
ou connection string. Nomes de recursos, região, plano e URLs públicas podem ser anotados.

| Data | Passo | O que foi escolhido / feito | Observações |
|---|---|---|---|
| | 1. Assinatura e regiões | Oferta: … · Regiões permitidas: … · Região escolhida: … | |
| | 2. Resource Group | Nome: `rg-agencia-empregos` · Região: … | |
| | 3. Orçamento | Nome: … · Valor: … · Alertas: … | |
| | 4. PostgreSQL | Servidor: … · Versão: … · Plano: … · Usuário admin: (não anotar a senha) | |
| | 4. PostgreSQL | Firewall: … · `azure.extensions`: … · Banco: `agencia_empregos` | |
| | 5. Storage | Conta: … · Redundância: … · Container: `curriculos` (privado) | |
| | 6. App Service | Nome: … · Plano: … · Runtime: … · URL: … | |
| | 6. App Service | Deploy: (Deployment Center / publish profile) · Workflow: … | |
| | 6. App Service | Variáveis criadas (só os **nomes**): … · Startup Command: … | |
| | 7. Static Web Apps | Nome: … · Plano: Free · URL: … · Workflow: … | |
| | 7. CORS | `CORS_ORIGINS` atualizado com a URL do Static Web App | |
| | 8. Teste ponta a ponta | … | |

---

## Sumário

- [0. Conceitos rápidos e arquitetura](#0-conceitos-rápidos-e-arquitetura)
- [1. Entrar no portal e conferir assinatura e regiões](#1-entrar-no-portal-e-conferir-assinatura-e-regiões)
- [2. Resource Group](#2-resource-group-rg-agencia-empregos)
- [3. Orçamento com alertas](#3-orçamento-com-alertas-us-50-e-us-80)
- [4. PostgreSQL (banco de dados)](#4-azure-database-for-postgresql--flexible-server-banco-de-dados)
- [5. Storage Account (currículos)](#5-storage-account--container-curriculos)
- [6. App Service (backend FastAPI)](#6-app-service-backend-fastapi)
- [7. Static Web Apps (frontend React)](#7-static-web-apps-frontend-react)
- [8. Teste ponta a ponta e checklist final](#8-teste-ponta-a-ponta-e-checklist-final)
- [9. Como economizar e como apagar tudo no fim](#9-como-economizar-e-como-apagar-tudo-no-fim)
- [10. (Fase do chatbot) Azure OpenAI: conferir cota e criar os modelos](#10-fase-do-chatbot-azure-openai-conferir-cota-e-criar-os-modelos)
- [Links úteis](#links-úteis)

---

## 0. Conceitos rápidos e arquitetura

- **Assinatura (Subscription / Assinatura):** a "conta que paga". A nossa provavelmente é a **Azure for Students**
  (US$ 100 de crédito, válidos por 12 meses, sem cartão). Quando o crédito acaba, os recursos são desligados — não
  chega cobrança surpresa, a menos que você faça upgrade para pago.
- **Região (Region / Região):** o datacenter onde o recurso fica (ex.: *Brazil South*, *East US 2*). A assinatura de
  estudante só deixa criar recursos em algumas regiões (normalmente 5). Usaremos **uma só** para tudo.
- **Resource Group (Grupo de recursos):** uma "pasta" que junta todos os recursos do projeto. Vantagem: ver o custo
  de tudo junto e, no fim, **apagar tudo de uma vez** apagando a pasta.
- **Recurso (Resource / Recurso):** cada serviço criado (o banco, o site, o armazenamento…).

### Como as peças se conectam

```
                         GitHub (repositório projeto-integrador, branch main)
                 push ────────────┬──────────────────────────────┐
                                  │ GitHub Actions               │ GitHub Actions
                                  │ (pasta frontend/)            │ (pasta backend/)
                                  ▼                              ▼
 Navegador ──HTTPS──►  Azure Static Web Apps          Azure App Service (Linux, Python 3.11)
 (usuário)             React + Vite (plano Free)      FastAPI + Gunicorn/Uvicorn (plano B1)
                                  │                              │
                                  └──── chamadas REST (JWT) ────►│
                                        VITE_API_URL             ├──► Azure Database for PostgreSQL
                                                                 │    Flexible Server (Burstable B1ms)
                                                                 │    banco "agencia_empregos"
                                                                 │    (DATABASE_URL)
                                                                 │
                                                                 └──► Azure Blob Storage
                                                                      container "curriculos" (privado)
                                                                      (AZURE_STORAGE_CONNECTION_STRING)

 Tudo dentro do Resource Group  rg-agencia-empregos  (mesma região permitida)
```

### Custo total estimado (aprox., conferir na calculadora)

| Serviço | Plano | Custo aprox./mês |
|---|---|---|
| Static Web Apps | Free | US$ 0 |
| App Service (Linux) | B1 | ~US$ 13 |
| PostgreSQL Flexible Server | Burstable B1ms, 32 GB | ~US$ 13–17 (pode estar coberto pelos serviços gratuitos da assinatura — conferir) |
| Storage Account | Standard LRS | < US$ 1 |
| **Total** | | **~US$ 30/mês** → o crédito de US$ 100 cobre dez/2026–jan/2027 com folga |

---

## 1. Entrar no portal e conferir assinatura e regiões

**O que é:** confirmar qual assinatura você tem e em quais regiões ela deixa criar recursos.

**Por que precisamos:** se você tentar criar algo numa região não permitida, a Azure recusa com o erro
`RequestDisallowedByAzure`. Descobrindo antes, evitamos retrabalho.

**Quanto custa:** nada.

### Passo a passo

1. Abra <https://portal.azure.com> e entre com a conta de estudante (e-mail institucional do SENAC ou a conta
   usada para ativar o Azure for Students).
2. Na barra de busca do topo, digite **Subscriptions / Assinaturas** e abra.
3. Clique na assinatura (provavelmente "Azure for Students").
4. Na página **Overview / Visão geral**, confira o campo **Offer / Oferta** (ou "Offer ID", ex.: `MS-AZR-0170P` =
   Azure for Students). Anote no Registro.
5. Ainda dentro da assinatura, no menu da esquerda, procure **Policies / Políticas** (às vezes fica em
   **Settings / Configurações**). Alternativa: busque **Policy / Política** na barra do topo e vá em
   **Assignments / Atribuições**.
6. Procure a atribuição chamada **"Allowed resource deployment regions"** (Regiões de implantação de recursos
   permitidas) e clique nela.
7. Abra a aba/seção **Parameters / Parâmetros**: ali está a lista de regiões permitidas. Anote no Registro.
8. **Escolha a região** do projeto entre as permitidas. Se *Brazil South* estiver na lista, ela é a mais próxima;
   senão, escolha uma das outras (ex.: uma dos EUA). Use **a mesma** para todos os passos seguintes.

> Para ver o crédito restante: busque **Education / Education Hub** no portal, ou acesse
> <https://www.microsoftazuresponsorships.com/>.

### Como saber que deu certo

Você sabe o nome da oferta e tem a lista de regiões permitidas anotada, com uma região escolhida.

### Erros comuns

- **Não aparece nenhuma assinatura:** a conta usada não é a que ativou o Azure for Students. Saia e entre com a
  outra conta (ícone do seu perfil, canto superior direito → *Switch directory / Trocar diretório* ou *Sign out*).
- **Não acho a política:** busque por "Allowed" dentro de Policy → Assignments, ou peça ao Claude no Chrome para
  procurar na página.
- **`RequestDisallowedByAzure` ao criar algo depois:** a região escolhida não está na lista. Volte aqui, confira a
  lista e crie de novo na região certa.

---

## 2. Resource Group `rg-agencia-empregos`

**O que é:** a "pasta" que vai guardar todos os recursos do projeto.

**Por que precisamos:** organização, custo somado por projeto e facilidade para apagar tudo no fim.

**Quanto custa:** nada (o grupo em si é grátis).

### Passo a passo

1. Busque **Resource groups / Grupos de recursos** na barra do topo.
2. Clique em **+ Create / + Criar**.
3. Preencha:
   - **Subscription / Assinatura:** a do passo 1.
   - **Resource group / Grupo de recursos:** `rg-agencia-empregos`
   - **Region / Região:** a região escolhida no passo 1.
4. (Opcional) Aba **Tags**: `projeto = agencia-empregos`.
5. Clique em **Review + create / Revisar + criar** → **Create / Criar**.

### Como saber que deu certo

Aparece a notificação "Resource group created" (sino no topo) e o grupo aparece na lista de Resource groups.

### Erros comuns

- **`RequestDisallowedByAzure`:** região não permitida (veja o passo 1).
- **Nome já existe:** você já criou antes. Use o existente.

---

## 3. Orçamento com alertas (US$ 50 e US$ 80)

**O que é:** um orçamento (*budget*) que manda e-mail quando o gasto chega a certos valores.

**Por que precisamos:** para não ser pego de surpresa e o crédito não acabar antes da entrega de janeiro/2027.

**Quanto custa:** nada.

### Passo a passo

1. Busque **Budgets / Orçamentos** na barra do topo (fica dentro de **Cost Management / Gerenciamento de Custos**).
2. Confira o **Scope / Escopo** no topo da página: deve ser a **assinatura** (clique e troque se for outro).
3. Clique em **+ Add / + Adicionar**.
4. Aba **Create a budget / Criar um orçamento**:
   - **Name / Nome:** `orcamento-agencia-empregos`
   - **Reset period / Período de redefinição:** `Monthly / Mensal` (ou *Annually / Anual*, se preferir ver o total).
   - **Creation date / Expiration date:** deixe o início no mês atual e o fim depois de jan/2027.
   - **Amount / Valor:** `100` (US$).
5. Avance para **Set alerts / Definir alertas** e crie duas condições:
   - Type **Actual / Real**, **% of budget = 50** → alerta em US$ 50.
   - Type **Actual / Real**, **% of budget = 80** → alerta em US$ 80.
   - (Se o portal pedir valor em vez de porcentagem, use 50 e 80 diretamente.)
6. **Alert recipients (email) / Destinatários:** seu e-mail.
7. Clique em **Create / Criar**.

### Como saber que deu certo

O orçamento aparece na lista de Budgets com o valor e os alertas configurados.

### Erros comuns

- **Não deixa criar no escopo do Resource Group / assinatura:** confira se o escopo está na assinatura certa.
- **Os dados de custo demoram:** o Cost Management atualiza com atraso de algumas horas (até ~1 dia). Normal.
- **Atenção:** o orçamento **só avisa**, não desliga nada. Quem desliga é você (veja o passo 9).

---

## 4. Azure Database for PostgreSQL – Flexible Server (banco de dados)

**O que é:** um servidor PostgreSQL gerenciado pela Azure (ela cuida de backup, atualizações e disponibilidade).

**Por que precisamos:** na v1 o banco era um arquivo SQLite; na v2 o backend usa PostgreSQL de verdade. A extensão
`vector` (pgvector) fica **permitida** agora para a fase do chatbot com IA.

**Quanto custa (aprox.):** Burstable **B1ms** + 32 GB ≈ **US$ 13–17/mês** se ficar ligado o mês todo. Pode estar
coberto pelos serviços gratuitos da assinatura — busque **Free services / Serviços gratuitos** no portal e veja se
"Azure Database for PostgreSQL" aparece. Dá para **parar** o servidor quando não estiver usando (veja 4.6).
Conferir na calculadora.

### 4.1 Criar o servidor

1. Busque **Azure Database for PostgreSQL flexible servers / Servidores flexíveis do Banco de Dados do Azure para
   PostgreSQL** na barra do topo.
2. Clique em **+ Create / + Criar**. Se o portal oferecer opções, escolha a criação **completa/avançada**
   ("Advanced create" ou similar) em vez de "Quick create", para escolher o tamanho.
3. Aba **Basics / Básico**:
   - **Subscription:** a sua. **Resource group:** `rg-agencia-empregos`.
   - **Server name / Nome do servidor:** um nome único no mundo todo, só minúsculas, números e hífen.
     Sugestão: `psql-agencia-empregos-<suas-iniciais>`. O endereço final será
     `<NOME_DO_SERVIDOR>.postgres.database.azure.com`.
   - **Region / Região:** a mesma do passo 1.
   - **PostgreSQL version / Versão:** `16`.
   - **Workload type / Tipo de carga de trabalho:** `Development / Desenvolvimento` (se existir essa opção).
   - **Compute + storage / Computação + armazenamento:** clique em **Configure server / Configurar servidor**:
     - **Compute tier / Camada:** `Burstable`
     - **Compute size / Tamanho:** `Standard_B1ms` (1 vCore, 2 GiB RAM)
     - **Storage size / Tamanho do armazenamento:** `32 GiB`
     - **Storage autogrowth / Crescimento automático:** desligado
     - **High availability / Alta disponibilidade:** desabilitada (custaria o dobro)
     - **Backup retention / Retenção de backup:** 7 dias (padrão); **Geo-redundancy:** desligado
     - Clique em **Save / Salvar**.
   - Se aparecer um aviso de **free tier / nível gratuito** para B1ms, ótimo — anote no Registro.
   - **Authentication / Autenticação:** `PostgreSQL authentication only / Somente autenticação do PostgreSQL`.
   - **Admin username / Nome de usuário administrador:** ex.: `agenciaadmin`. Não pode ser `admin`, `postgres`,
     `root`, `azure_superuser` etc. (pode anotar o usuário no Registro).
   - **Password / Senha:** `<SUA_SENHA>` — longa (20+ caracteres) e **só com letras maiúsculas, minúsculas e
     números**. Evite `@ : / # ? % &` e espaços: eles quebram a `DATABASE_URL` (veja 4.5). Guarde no seu
     gerenciador de senhas. **Não** anote aqui.
4. Aba **Networking / Rede**:
   - **Connectivity method / Método de conectividade:** `Public access (allowed IP addresses) / Acesso público`.
   - Marque **"Allow public access from any Azure service within Azure to this server"** (Permitir acesso público
     de qualquer serviço do Azure). É isso que deixa o App Service conectar.
   - Clique em **+ Add current client IP address / + Adicionar endereço IP do cliente atual** — libera o seu
     computador (para testar e rodar migrações daqui).
5. Abas **Security / Segurança** e **Tags:** pode deixar o padrão.
6. **Review + create / Revisar + criar** → confira o resumo de custo estimado → **Create / Criar**.
7. Espere a implantação (5 a 15 minutos). Quando terminar, clique em **Go to resource / Ir para o recurso**.

> **Sobre a segurança do firewall:** "qualquer serviço do Azure" inclui serviços de outros clientes da Azure — por
> isso a senha forte é obrigatória. Para um projeto acadêmico, é o equilíbrio aceitável entre simplicidade e
> segurança (a alternativa, rede privada/VNet, é bem mais complexa e paga).

### 4.2 Permitir a extensão VECTOR

1. No servidor, menu da esquerda → **Settings / Configurações** → **Server parameters / Parâmetros do servidor**.
2. Na busca da página, digite `azure.extensions`.
3. Na coluna **Value / Valor**, abra a lista e marque **VECTOR**.
4. Clique em **Save / Salvar**. Uma pequena implantação roda; espere terminar.

> Isso só **permite** a extensão. Quem vai de fato criá-la no banco (`CREATE EXTENSION vector;`) é o backend
> (migração Alembic) na fase do chatbot.

### 4.3 Criar o banco `agencia_empregos`

1. No servidor, menu **Settings / Configurações** → **Databases / Bancos de dados**.
2. **+ Add / + Adicionar** → nome `agencia_empregos` → **Save / Salvar**.

### 4.4 Anotar o endereço (host)

Na **Overview / Visão geral** do servidor, copie o **Server name / Nome do servidor** completo, algo como
`<NOME_DO_SERVIDOR>.postgres.database.azure.com`. Esse é o **HOST**. (O host pode ir no Registro; a senha não.)

### 4.5 Montar a `DATABASE_URL`

O backend lê o banco de uma única variável, no formato:

```
postgresql+psycopg2://USUARIO:SENHA@HOST:5432/agencia_empregos?sslmode=require
```

Exemplo **com placeholders** (troque pelos seus valores **só na hora de colar no App Service**, nunca aqui):

```
postgresql+psycopg2://<USUARIO_ADMIN>:<SUA_SENHA>@<NOME_DO_SERVIDOR>.postgres.database.azure.com:5432/agencia_empregos?sslmode=require
```

- `?sslmode=require` é obrigatório: a Azure só aceita conexão criptografada.
- Se a senha tiver caractere especial, ele precisa ser "codificado" (ex.: `@` vira `%40`). Por isso a dica de
  usar só letras e números.
- Essa URL é um **segredo** (contém a senha). Ela vai apenas nas variáveis do App Service (passo 6).

### 4.6 Como PARAR e religar o servidor (economia)

- **Parar:** servidor → **Overview / Visão geral** → botão **Stop / Parar** no topo (só aparece com o status
  **Ready / Pronto**) → confirmar. Status vira *Stopping* e depois *Stopped*.
- **Religar:** mesma tela → **Start / Iniciar**. Leva alguns minutos.
- Parado, você **não paga a computação**, mas **continua pagando o armazenamento** (pouco).
- A Azure **religa sozinha depois de 7 dias** parado. Se quiser mantê-lo parado, pare de novo.
- Com o banco parado, o backend no App Service dá erro — religue antes de testar ou apresentar.

### Como saber que deu certo

- Status do servidor **Ready / Pronto** (ou *Available*).
- Em **Networking / Rede**, a caixa "Allow public access from any Azure service" marcada e o seu IP na lista.
- Em **Server parameters**, `azure.extensions` mostra `VECTOR`.
- Em **Databases**, aparece `agencia_empregos`.

### Erros comuns

- **`RequestDisallowedByAzure`:** região não permitida.
- **"The selected SKU is not available in this region" / sem cota:** a assinatura de estudante às vezes não tem
  cota para Postgres em uma região. Tente outra região **permitida** (e use essa mesma região nos outros recursos;
  anote no Registro). Assinaturas de estudante **não** podem pedir aumento de cota.
- **Nome do servidor já em uso:** o nome é global; acrescente iniciais ou números.
- **Timeout ao conectar do seu computador:** seu IP mudou (internet de casa troca de IP). Em **Networking**, clique
  de novo em "Add current client IP address" e **Save**.
- **`password authentication failed`:** senha errada ou com caractere especial não codificado na URL.
- **`SSL connection is required`:** faltou `?sslmode=require` no fim da URL.

---

## 5. Storage Account + container `curriculos`

**O que é:** um "HD na nuvem" da Azure. Dentro dele, o **Blob Storage** guarda arquivos em **containers** (pastas).

**Por que precisamos:** os currículos (PDF/DOCX) enviados pelos candidatos. O App Service não é lugar para guardar
arquivos (o disco dele pode ser recriado). O container é **privado**: só o backend acessa.

**Quanto custa (aprox.):** Standard LRS com poucos arquivos: **menos de US$ 1/mês**. Conferir na calculadora.

### Passo a passo

1. Busque **Storage accounts / Contas de armazenamento** → **+ Create / + Criar**.
2. Aba **Basics / Básico**:
   - **Resource group:** `rg-agencia-empregos`.
   - **Storage account name / Nome:** único no mundo, **3–24 letras minúsculas e números, sem hífen**.
     Sugestão: `stagenciaempregos<iniciais>`.
   - **Region / Região:** a mesma do projeto.
   - **Primary service / Serviço primário** (se perguntar): *Azure Blob Storage or Azure Data Lake Storage Gen2*.
   - **Performance / Desempenho:** `Standard`.
   - **Redundancy / Redundância:** `Locally-redundant storage (LRS)`.
3. Aba **Advanced / Avançado:** deixe **desmarcado** "Allow enabling anonymous access on individual containers"
   (Permitir acesso anônimo). Mantenha "Require secure transfer" ligado e TLS mínimo 1.2 (padrões).
4. Demais abas: padrão. **Review + create** → **Create**. Espere (1–2 min) → **Go to resource**.
5. Criar o container: menu da esquerda → **Data storage / Armazenamento de dados** → **Containers / Contêineres**
   → **+ Container** (ou "+ Add container"):
   - **Name / Nome:** `curriculos`
   - **Anonymous access level / Nível de acesso anônimo:** `Private (no anonymous access) / Privado`
   - **Create / Criar**.
6. Pegar a connection string: menu **Security + networking / Segurança + rede** → **Access keys / Chaves de
   acesso** → em **key1**, clique em **Show / Mostrar** ao lado de **Connection string** → copie.
   Ela começa com `DefaultEndpointsProtocol=https;AccountName=...` e contém a chave — **é segredo**.
   Vai só no App Service como `AZURE_STORAGE_CONNECTION_STRING` (passo 6).

### Como saber que deu certo

- A conta aparece no Resource Group, com redundância LRS.
- Em **Containers**, existe `curriculos` com acesso **Private**.
- Você conseguiu copiar a connection string (e guardou com segurança, fora do repositório).

### Erros comuns

- **Nome inválido:** maiúsculas, hífen ou mais de 24 caracteres. Só minúsculas e números.
- **Nome já em uso:** é global; mude o sufixo.
- **Não aparece "Access keys" ou a chave está desabilitada:** procure em **Configuration / Configuração** a opção
  **"Allow storage account key access"** e deixe **Enabled**. (Se uma política da assinatura bloquear, anote no
  Registro e avise — o backend precisaria de outra forma de autenticação.)
- **Arquivo abre no navegador sem login:** o container ficou público. Mude o nível de acesso para *Private*.

---

## 6. App Service (backend FastAPI)

**O que é:** o serviço que roda o nosso backend Python (FastAPI) num servidor Linux gerenciado. Um **App Service
Plan** é a "máquina" (o plano B1); o **Web App** é o aplicativo que roda nela.

**Por que precisamos:** é a API que o frontend chama, que fala com o banco e com o Storage.

**Quanto custa (aprox.):** plano **B1 Linux ≈ US$ 13/mês**. Atenção: o plano cobra **enquanto existir**, mesmo com o
app parado (veja o passo 9). F1 (grátis) é plano B se o crédito apertar, com limite de 60 min de CPU/dia.
Conferir na calculadora.

### 6.1 Criar o Web App

1. Busque **App Services / Serviços de Aplicativos** → **+ Create / + Criar** → **Web App / Aplicativo Web**.
2. Aba **Basics / Básico**:
   - **Resource group:** `rg-agencia-empregos`.
   - **Name / Nome:** único no mundo. Sugestão: `app-agencia-empregos-<iniciais>`. A URL será
     `https://<NOME_DO_APP>.azurewebsites.net` (se o portal oferecer "Secure unique default hostname", a URL ganha
     um sufixo aleatório — tudo bem, use a URL que aparecer na Overview).
   - **Publish / Publicar:** `Code / Código`.
   - **Runtime stack / Pilha de runtime:** `Python 3.11`.
   - **Operating System / Sistema operacional:** `Linux`.
   - **Region / Região:** a mesma do projeto.
   - **Linux Plan / Plano:** **Create new / Criar novo** → `asp-agencia-empregos`.
   - **Pricing plan / Plano de preços:** `Basic B1` (se não aparecer, clique em "Explore pricing plans" e procure
     B1 na categoria *Dev/Test*).
3. Aba **Database:** **não** crie banco aqui (já temos o do passo 4).
4. Aba **Deployment / Implantação:** pode deixar *Continuous deployment* **desabilitado** agora (faremos no
   Deployment Center em 6.2). Se houver a opção **Basic authentication / Autenticação básica**, deixe **Enable**
   apenas se for precisar do plano B com *publish profile* (6.3).
5. Aba **Monitoring / Monitoramento:** **Application Insights = No** (economiza; usaremos o Log stream).
6. **Review + create** → **Create**. Espere → **Go to resource**.
7. Na **Overview**, copie o **Default domain / Domínio padrão** — é a URL da API (pode ir no Registro).

### 6.2 Ligar ao GitHub pelo Deployment Center

O nosso repositório tem o backend **dentro da pasta `backend/`** (e o frontend em `frontend/`). O assistente da
Azure, por padrão, acha que o app está na **raiz** do repositório. Por isso, depois de gerar o workflow, vamos
ajustá-lo para apontar para `backend`.

1. No Web App, menu **Deployment / Implantação** → **Deployment Center / Centro de Implantação**.
2. Aba **Settings / Configurações**:
   - **Source / Origem:** `GitHub`.
   - Clique em **Authorize / Autorizar** e entre na sua conta do GitHub.
   - **Organization:** a sua conta. **Repository:** `projeto-integrador`. **Branch:** `main`.
   - **Build provider:** `GitHub Actions`.
   - **Authentication type:** deixe o padrão (normalmente *User-assigned identity*). Se não funcionar, use
     *Basic authentication*.
3. Clique em **Save / Salvar**. A Azure cria um arquivo de workflow no repositório, algo como
   `.github/workflows/main_<NOME_DO_APP>.yml`, **fazendo um commit direto na `main`**.
4. No seu computador: `git pull --rebase origin main` para trazer esse arquivo.
5. **Ajustar o workflow para a pasta `backend`.** Abra o arquivo gerado. Ele tem um job `build` parecido com:

   ```yaml
         - name: Install dependencies
           run: pip install -r requirements.txt

         - name: Zip artifact for deployment
           run: zip release.zip ./* -r
   ```

   Faça os comandos rodarem dentro de `backend` e o zip conter só o backend, por exemplo:

   ```yaml
         - name: Install dependencies
           working-directory: backend
           run: pip install -r requirements.txt

         - name: Zip artifact for deployment
           run: cd backend && zip ../release.zip ./* -r
   ```

   (Os nomes dos passos podem variar conforme a versão do modelo da Azure; a ideia é: **tudo que olha para
   `requirements.txt` e o pacote enviado devem ser da pasta `backend`**. O conteúdo enviado tem que ter
   `requirements.txt` e a pasta `app/` **na raiz do zip**.) Se o arquivo tiver um passo que envia a pasta `venv`,
   tire-a — quem instala as dependências no servidor é o próprio App Service
   (`SCM_DO_BUILD_DURING_DEPLOYMENT=true`, em 6.4).
6. Commit e push (`git add .github/workflows/<arquivo>.yml`, commit `ci: deploy do backend a partir de backend/`,
   `git pull --rebase origin main`, `git push origin HEAD:main`).
7. Acompanhe no GitHub → aba **Actions**: o workflow deve ficar verde.

> **Lembrete:** push na `main` também redeploya a v1 (Hostinger/Streamlit). Isso é esperado.

### 6.3 Plano B: conta institucional bloqueou a conexão com o GitHub (publish profile)

Se o passo **Authorize** falhar (ex.: a conta do SENAC não permite autorizar apps), use o *publish profile*:

1. No Web App, menu **Configuration / Configuração** → aba **General settings / Configurações gerais** → ligue
   **SCM Basic Auth Publishing Credentials** → **Save**. (Sem isso o botão do passo 2 fica desabilitado.)
2. Na **Overview**, clique em **Download publish profile / Baixar perfil de publicação**. Baixa um arquivo `.PublishSettings`
   — ele é um **segredo** (contém senha de deploy). **Não** coloque no repositório; apague do computador depois.
3. No GitHub: repositório → **Settings** → **Secrets and variables** → **Actions** → **New repository secret**:
   - **Name:** `AZURE_WEBAPP_PUBLISH_PROFILE`
   - **Secret:** cole o conteúdo inteiro do arquivo baixado.
4. Crie o workflow `.github/workflows/backend-azure.yml` (pode pedir ao Claude), por exemplo:

   ```yaml
   name: Deploy backend (Azure App Service)
   on:
     push:
       branches: [main]
       paths: ['backend/**', '.github/workflows/backend-azure.yml']
     workflow_dispatch:
   jobs:
     deploy:
       runs-on: ubuntu-latest
       steps:
         - uses: actions/checkout@v4
         - uses: azure/webapps-deploy@v3
           with:
             app-name: <NOME_DO_APP>
             publish-profile: ${{ secrets.AZURE_WEBAPP_PUBLISH_PROFILE }}
             package: backend
   ```

   Com `SCM_DO_BUILD_DURING_DEPLOYMENT=true` (6.4), o App Service instala o `requirements.txt` sozinho.
5. Commit, push e acompanhe na aba **Actions**.

### 6.4 Variáveis de ambiente (Application settings)

O backend lê a configuração de variáveis de ambiente. No portal novo elas ficam em **Settings / Configurações** →
**Environment variables / Variáveis de ambiente** → aba **App settings / Configurações de aplicativo**. Em portais
mais antigos: **Configuration / Configuração** → **Application settings**.

Para cada linha abaixo: **+ Add / + Adicionar** → **Name** e **Value** → **Apply / Aplicar**. No fim, clique em
**Apply / Save** no rodapé da página e confirme (o app reinicia).

| Name | Value (placeholder — o valor real só no portal) | O que é |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg2://<USUARIO_ADMIN>:<SUA_SENHA>@<NOME_DO_SERVIDOR>.postgres.database.azure.com:5432/agencia_empregos?sslmode=require` | Conexão com o PostgreSQL (passo 4.5) |
| `SECRET_KEY` | `<CHAVE_ALEATORIA_LONGA>` | Assina os tokens de login (JWT). Veja abaixo como gerar |
| `CORS_ORIGINS` | `https://<NOME_DO_STATIC_WEB_APP>.azurestaticapps.net` | Quais sites podem chamar a API. Preencha no passo 7.4; vários endereços separados por vírgula, sem barra no fim |
| `ADMIN_EMAIL` | `<EMAIL_DO_ADMIN>` | Usuário administrador criado na primeira subida |
| `ADMIN_SENHA` | `<SENHA_DO_ADMIN>` | Senha desse administrador (forte, diferente da do banco) |
| `ADMIN_NOME` | `<NOME_DO_ADMIN>` | Nome exibido do administrador |
| `AZURE_STORAGE_CONNECTION_STRING` | `<CONNECTION_STRING_DO_STORAGE>` | Copiada em Access keys (passo 5) |
| `AZURE_STORAGE_CONTAINER` | `curriculos` | Nome do container |
| `SCM_DO_BUILD_DURING_DEPLOYMENT` | `true` | Faz o App Service instalar o `requirements.txt` a cada deploy |

**Como gerar a `SECRET_KEY`:** no seu computador (com Python instalado), rode

```bash
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

copie o resultado e cole direto no campo Value do portal. Não salve em arquivo do projeto. (Alternativa sem Python:
abra o **Cloud Shell** — ícone `>_` no topo do portal — e rode `openssl rand -hex 32`.)

> Valores dessas variáveis **nunca** vão para este guia, para o `.env` versionado ou para mensagens de commit.
> Neste guia, no Registro, anote só **quais nomes** foram criados.

### 6.5 Startup Command (comando de inicialização)

1. **Configuration / Configuração** → aba **General settings / Configurações gerais** (em alguns portais aparece
   como "Stack settings").
2. Campo **Startup Command / Comando de inicialização**:

   ```
   gunicorn -w 2 -k uvicorn.workers.UvicornWorker app.main:app --bind 0.0.0.0:8000
   ```

   > **Confirmar com o que o backend documentar** (README/`docs/arquitetura.md`): o comando final pode mudar (ex.:
   > rodar `alembic upgrade head` antes, ou outro número de workers). Para esse comando funcionar, o pacote
   > `gunicorn` precisa estar no `backend/requirements.txt`.
3. **Save / Salvar** → confirme. O app reinicia.

### 6.6 Ver os erros: Log stream

1. Primeiro ligue os logs: menu **Monitoring / Monitoramento** → **App Service logs / Logs do Serviço de
   Aplicativo** → **Application logging = File System / Sistema de Arquivos** → retenção de poucos dias → **Save**.
2. Depois: **Monitoring / Monitoramento** → **Log stream / Fluxo de log**. Ali aparecem, ao vivo, as mensagens de
   inicialização e os erros do Python (tracebacks).
3. Outra ajuda: **Diagnose and solve problems / Diagnosticar e resolver problemas** → *Availability and
   Performance*.

### 6.7 Testar

1. Abra `https://<NOME_DO_APP>.azurewebsites.net/` → deve responder um JSON com `"message": "Agência de Empregos API"`.
2. Abra `https://<NOME_DO_APP>.azurewebsites.net/docs` → abre o **Swagger** com a lista de endpoints.
3. No Swagger, teste o login com o admin configurado em `ADMIN_EMAIL`/`ADMIN_SENHA`.

> A primeira abertura depois de um deploy pode levar 1–2 minutos (o container está subindo). Atualize a página.

### Como saber que deu certo

- Workflow verde na aba **Actions** do GitHub.
- `/docs` abre e o login do admin funciona (sinal de que o banco conectou).
- No Log stream não há traceback em loop.

### Erros comuns

- **Página padrão da Azure ("Your web app is running and waiting for your content"):** o deploy ainda não chegou ou
  foi enviado o conteúdo errado. Confira a aba Actions e se o zip tem `requirements.txt` e `app/` na raiz.
- **`ModuleNotFoundError: No module named 'app'`:** foi enviado o repositório inteiro em vez da pasta `backend`
  (ajuste o workflow, 6.2 passo 5).
- **`Could not find setup.py or requirements.txt`:** mesmo motivo acima, ou faltou
  `SCM_DO_BUILD_DURING_DEPLOYMENT=true`.
- **`gunicorn: command not found` / `No module named gunicorn`:** falta `gunicorn` no `backend/requirements.txt`.
- **`SECRET_KEY environment variable is not set`:** variável não criada ou o **Save/Apply** final não foi clicado.
- **"Container didn't respond to HTTP pings on port 8000" / Application Error:** o comando de inicialização está
  errado ou o app quebrou ao subir — veja o traceback no Log stream.
- **Timeout ou "could not connect to server" com o Postgres:** o servidor está **parado**, ou falta marcar "Allow
  public access from any Azure service" (passo 4.1).
- **`password authentication failed` / `SSL connection is required`:** veja os erros do passo 4.
- **Erro de autorização no Deployment Center:** use o plano B (6.3).

---

## 7. Static Web Apps (frontend React)

**O que é:** hospedagem para sites "estáticos" (HTML/JS/CSS prontos), como o build do React/Vite. Ele mesmo cria um
workflow no GitHub que compila e publica o site a cada push.

**Por que precisamos:** é a cara do sistema — as telas que o usuário vê.

**Quanto custa:** plano **Free = US$ 0**.

### 7.1 Criar o Static Web App

1. Busque **Static Web Apps / Aplicativos Web Estáticos** → **+ Create / + Criar**.
2. Aba **Basics / Básico**:
   - **Resource group:** `rg-agencia-empregos`.
   - **Name / Nome:** `swa-agencia-empregos`.
   - **Plan type / Tipo de plano:** `Free`.
   - **Region / Região** (às vezes "Region for Azure Functions API and staging environments"): o Static Web Apps só
     oferece algumas regiões. Escolha a do projeto se estiver na lista; senão, uma da lista que também seja
     **permitida** pela assinatura (o site em si é servido globalmente, então isso não deixa o site lento).
     Anote no Registro.
   - **Source / Origem:** `GitHub` → **Sign in with GitHub** (se pedir).
   - **Organization:** a sua conta. **Repository:** `projeto-integrador`. **Branch:** `main`.
3. **Build Details / Detalhes do build:**
   - **Build Presets:** `React` (ou `Vite`, se existir).
   - **App location / Local do aplicativo:** `/frontend`
   - **Api location / Local da API:** deixe **vazio** (nossa API é o App Service).
   - **Output location / Local de saída:** `dist` (o Vite gera em `dist`; o preset React às vezes sugere `build`
     — **troque para `dist`**).
4. **Review + create** → **Create**. Espere → **Go to resource**.
5. A Azure faz um commit na `main` com um workflow como
   `.github/workflows/azure-static-web-apps-<nome-aleatorio>.yml` e cria sozinha o segredo do token de deploy no
   GitHub. Faça `git pull --rebase origin main` no seu computador.

### 7.2 Definir `VITE_API_URL` no workflow

O Vite "embute" as variáveis `VITE_*` **na hora do build**. Por isso a URL da API vai no workflow do GitHub Actions
(não adianta configurar só no portal).

1. Abra o workflow gerado em `.github/workflows/azure-static-web-apps-<nome-aleatorio>.yml`.
2. No passo que usa `Azure/static-web-apps-deploy@v1`, depois do bloco `with:`, acrescente um bloco `env:`
   **no mesmo nível** de `with:`:

   ```yaml
           with:
             # ... (não mexa no que já existe aqui: token, app_location, output_location...)
             app_location: "/frontend"
             api_location: ""
             output_location: "dist"
           env:
             VITE_API_URL: https://<NOME_DO_APP>.azurewebsites.net
   ```

   A URL da API **não é segredo** (é pública), então pode ficar no arquivo. Se preferir, crie no GitHub
   (Settings → Secrets and variables → Actions → aba **Variables**) uma variável `VITE_API_URL` e use
   `VITE_API_URL: ${{ vars.VITE_API_URL }}`.
3. Commit (`ci: VITE_API_URL no deploy do frontend`), `git pull --rebase origin main`, `git push origin HEAD:main`.
4. Acompanhe na aba **Actions** até ficar verde.

### 7.3 Pegar a URL do site

No Static Web App, **Overview / Visão geral** → **URL**, algo como
`https://<nome-aleatorio>.azurestaticapps.net`. Anote no Registro.

### 7.4 Voltar no App Service e liberar o CORS

Sem isso, o navegador bloqueia as chamadas do site para a API.

1. Vá no **App Service** → **Environment variables / Variáveis de ambiente** (ou Configuration → Application
   settings).
2. Edite `CORS_ORIGINS` com a URL do passo 7.3, **sem barra no final**:
   `https://<nome-aleatorio>.azurestaticapps.net`.
   Para também testar o frontend local, use vírgula: `https://<nome-aleatorio>.azurestaticapps.net,http://localhost:5173`.
3. **Apply / Save** e confirme (o app reinicia).

> Não confunda com o menu **CORS** do próprio App Service (em *API → CORS*): deixe-o **vazio**. Quem cuida do CORS
> é o FastAPI, pela variável `CORS_ORIGINS`. Usar os dois ao mesmo tempo causa conflito.

### Como saber que deu certo

- Workflow do Static Web Apps verde na aba **Actions**.
- A URL `.azurestaticapps.net` abre a tela do sistema.
- Ao fazer login no site, o navegador **não** mostra erro de CORS (F12 → aba *Console*).

### Erros comuns

- **Build falha com "Could not find package.json" / pasta errada:** `app_location` deve ser `/frontend`.
- **Build passa mas o site fica em branco ou "404":** `output_location` deve ser `dist`.
- **Site chama `http://localhost:8000`:** `VITE_API_URL` não entrou no build (bloco `env:` no lugar errado ou
  faltou fazer novo push depois de editar).
- **Erro "blocked by CORS policy" no Console:** `CORS_ORIGINS` sem a URL exata do site (com `https://`, sem barra
  no fim) ou o App Service não reiniciou.
- **Atualizar a página numa rota (ex.: `/vagas`) dá 404:** o React Router precisa de um arquivo
  `staticwebapp.config.json` com *navigationFallback* para `/index.html` no frontend (tarefa de código do frontend).
- **Mixed content:** a `VITE_API_URL` precisa começar com `https://`.

---

## 8. Teste ponta a ponta e checklist final

Faça na ordem, de preferência numa janela anônima do navegador:

1. Postgres com status **Ready** (se estava parado, **Start** e espere).
2. `https://<NOME_DO_APP>.azurewebsites.net/docs` abre.
3. Abra o site `https://<nome-aleatorio>.azurestaticapps.net`.
4. Faça login com o admin. Navegue pelas telas principais (vagas, candidatos, candidaturas, dashboard).
5. Crie um candidato de teste e **envie um currículo** (PDF pequeno).
6. No portal: **Storage account** → **Containers** → `curriculos` → o arquivo deve aparecer lá.
7. Baixe/abra o currículo pelo sistema — deve funcionar. Tente abrir a URL do blob direto, sem login: **deve falhar**
   (container privado).
8. Faça logout e login com um usuário candidato: ele deve ver só os próprios dados (regras de LGPD da v2).
9. Olhe o **Log stream** do App Service durante o teste: nada de traceback.

### Checklist final

- [ ] Assinatura conferida e região escolhida está entre as permitidas
- [ ] Tudo dentro de `rg-agencia-empregos`, na mesma região (exceto, se necessário, a região do Static Web Apps)
- [ ] Orçamento com alertas em US$ 50 e US$ 80
- [ ] PostgreSQL B1ms, versão 16, 32 GB, firewall com "Azure services" + IP local, `VECTOR` permitido, banco
      `agencia_empregos`
- [ ] Storage Standard LRS, container `curriculos` privado
- [ ] App Service B1 Linux Python 3.11, deploy pela `main` a partir de `backend/`, workflow verde
- [ ] Todas as variáveis criadas no App Service (`DATABASE_URL`, `SECRET_KEY`, `CORS_ORIGINS`, `ADMIN_EMAIL`,
      `ADMIN_SENHA`, `ADMIN_NOME`, `AZURE_STORAGE_CONNECTION_STRING`, `AZURE_STORAGE_CONTAINER`,
      `SCM_DO_BUILD_DURING_DEPLOYMENT`)
- [ ] Startup Command configurado (conferido com o backend)
- [ ] Static Web Apps Free, `frontend/` → `dist`, `VITE_API_URL` no workflow, workflow verde
- [ ] `CORS_ORIGINS` com a URL do Static Web App
- [ ] Teste ponta a ponta (login, telas, upload/download de currículo) ok
- [ ] Nenhum segredo commitado (`git log -p` / busca por "AccountKey", "password" no repositório)
- [ ] Registro no topo deste arquivo preenchido

---

## 9. Como economizar e como apagar tudo no fim

### Economizar no dia a dia

- **PostgreSQL:** pare quando não estiver usando (passo 4.6). Lembre que ele religa sozinho após 7 dias.
- **App Service:** o botão **Stop** do Web App **não para a cobrança** — quem cobra é o **plano** B1. Para
  economizar de verdade num período longo sem uso:
  - mude o plano para **F1 (Free)**: App Service → **Scale up (App Service plan) / Escalar verticalmente** →
    escolha F1 → **Select/Apply** (limite de 60 min de CPU/dia; volte para B1 antes de apresentar); ou
  - apague o App Service e o plano e recrie depois (mais trabalho).
- **Application Insights:** deixamos desligado. Se ligar, pode gerar custo por volume de logs.
- **Acompanhe o gasto:** **Cost Management → Cost analysis / Análise de custo**, filtrando pelo Resource Group,
  ou o Education Hub / <https://www.microsoftazuresponsorships.com/>.

### Apagar tudo no fim do projeto

> Só faça isso **depois da entrega e da apresentação**, e depois de fazer backup do que quiser guardar
> (ex.: exportar o banco com `pg_dump` e baixar os currículos de teste, se necessário).

1. **Resource groups / Grupos de recursos** → `rg-agencia-empregos`.
2. **Delete resource group / Excluir grupo de recursos** (no topo).
3. Digite o nome `rg-agencia-empregos` para confirmar → **Delete / Excluir**.
4. Espere alguns minutos: banco, storage, App Service, plano e Static Web App somem juntos — e a cobrança para.
5. Limpeza no GitHub (para os workflows não ficarem falhando):
   - apague ou desative os workflows da Azure em `.github/workflows/` (o do App Service e o do Static Web Apps);
   - em **Settings → Secrets and variables → Actions**, apague os segredos da Azure (token do Static Web Apps,
     `AZURE_WEBAPP_PUBLISH_PROFILE` se usou, e os criados pelo Deployment Center).
6. (Opcional) Apague o orçamento em **Budgets** — ele não custa nada, então pode ficar.

---

## 10. (Fase do chatbot) Azure OpenAI: conferir cota e criar os modelos

**O que é:** o serviço da Azure que dá acesso aos modelos da OpenAI. Vamos usar dois:
`gpt-4o-mini` (a LLM que responde no chat) e `text-embedding-3-small` (transforma textos de vagas e candidatos em
vetores, guardados no próprio PostgreSQL com pgvector).

**Por que precisamos:** é o "cérebro" do chatbot da fase 3 (RAG + LangChain), mantendo tudo dentro da Azure
(decisão do dono, 2026-12-03).

**Quanto custa (aprox.):** cobra por token usado. Para o volume de um projeto acadêmico, centavos de dólar por mês —
confira na calculadora de preços.

**⚠️ Limite da assinatura de estudante:** a documentação da Microsoft limita o Azure for Students a cerca de
**1.000 tokens por minuto** por modelo, e o modelo só pode ser criado numa das suas 5 regiões permitidas se ele existir
lá. Uma pergunta com RAG gasta 1.500–3.000 tokens. Por isso o **primeiro passo é conferir a cota** antes de qualquer código.

**Passo a passo (conferir a cota — 2 minutos):**
1. Abra <https://ai.azure.com> (Azure AI Foundry) com a mesma conta.
2. Procure **Quota / Cota** (em "Management center" / "Centro de gerenciamento").
3. Veja, para cada uma das suas regiões permitidas, quanto aparece para **gpt-4o-mini** e **text-embedding-3-small**
   (em TPM = tokens por minuto). Anote no "Registro do que foi feito".

**Passo a passo (criar, se houver cota):**
1. No portal, **Create a resource / Criar um recurso** → busque **Azure OpenAI** → Resource group `rg-agencia-empregos`,
   região permitida que tenha cota, plano **Standard S0**.
2. Abra o recurso → **Go to Azure AI Foundry portal** → **Deployments / Implantações** → **Deploy model** →
   `gpt-4o-mini` (tipo Standard) e depois `text-embedding-3-small`. Anote os **nomes das implantações**.
3. No recurso, **Keys and Endpoint / Chaves e ponto de extremidade**: copie o **Endpoint** e uma **Key**.
4. No App Service → **Configuration / Variáveis de ambiente**, adicione (sem colocar valores neste guia):
   `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_CHAT_DEPLOYMENT`,
   `AZURE_OPENAI_EMBEDDING_DEPLOYMENT`, `AZURE_OPENAI_API_VERSION` (confirmar com o que o backend documentar).

**Como saber que deu certo:** no Foundry, **Playground → Chat**, escolha a implantação `gpt-4o-mini`, mande "olá" e
receba resposta.

**Erros comuns:**
- `RequestDisallowedByAzure` → a região escolhida não é uma das 5 permitidas.
- "Insufficient quota" / cota 0 → a assinatura não libera esse modelo nessa região. **Plano B (ainda na Azure):**
  embeddings no Azure OpenAI (volume pequeno, cabe devagar na cota) e o chat com **Ollama numa Máquina Virtual** ligada só
  para testes e apresentação — o código (LangChain) troca de LLM por configuração.
- 429 "Too Many Requests" durante o uso → bateu o limite de tokens por minuto; espere um minuto.

---

## Links úteis

- Portal: <https://portal.azure.com>
- Calculadora de preços: <https://azure.microsoft.com/pricing/calculator/>
- Azure for Students — acompanhar uso e criar orçamentos: <https://learn.microsoft.com/azure/education-hub/navigate-costs>
- Criar e gerenciar orçamentos: <https://learn.microsoft.com/azure/cost-management-billing/costs/tutorial-acm-create-budgets>
- PostgreSQL — permitir extensões (`azure.extensions`): <https://learn.microsoft.com/azure/postgresql/extensions/how-to-allow-extensions>
- PostgreSQL — pgvector: <https://learn.microsoft.com/azure/postgresql/extensions/how-to-use-pgvector>
- PostgreSQL — parar o servidor: <https://learn.microsoft.com/azure/postgresql/configure-maintain/how-to-stop-server>
- App Service — configurar app Python no Linux (startup, build, troubleshooting): <https://learn.microsoft.com/azure/app-service/configure-language-python>
- App Service — deploy com GitHub Actions: <https://learn.microsoft.com/azure/app-service/deploy-github-actions>
- Static Web Apps — configuração do build (`app_location`, `output_location`, `env`): <https://learn.microsoft.com/azure/static-web-apps/build-configuration>
- Static Web Apps — `staticwebapp.config.json` (fallback de rotas): <https://learn.microsoft.com/azure/static-web-apps/configuration>
- Azure OpenAI — cotas e limites (inclui Azure for Students): <https://learn.microsoft.com/azure/ai-foundry/openai/quotas-limits>
