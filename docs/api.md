# 📡 Documentação da API

Base URL de produção: `https://api.alvesmotionlab.com.br`  
Documentação interativa (Swagger): `https://api.alvesmotionlab.com.br/docs`

---

## Autenticação

> **v2:** todos os endpoints exigem login, exceto `GET /` (verificação de saúde), `POST /auth/login` e
> `POST /auth/registro`. Sem token → **401**; com token mas sem permissão → **403**. As regras de perfil ficam na
> camada de serviços do backend (`backend/app/services/`), não no frontend.

Todos os endpoints marcados com 🔒 exigem o header:

```
Authorization: Bearer <token>
```

O token é obtido no endpoint `POST /auth/login`.

### Perfis de acesso

| Perfil | Permissões |
|---|---|
| `admin` | Acesso total — gerencia usuários, empresas, vagas, candidatos e candidaturas |
| `recrutador` | Cria e edita vagas e empresas, atribui recrutadores. Vê **só os candidatos e candidaturas das vagas dele** (`vagas.recrutador_id`), atualiza o status dessas candidaturas e baixa esses currículos |
| `visualizador` | Candidato: lê vagas e empresas; vê e edita **só o próprio** cadastro, currículo e candidaturas; candidata-se só em nome próprio |

### Mudanças de contrato na v2 (permissões / LGPD)

| Endpoint | v1 | v2 |
|---|---|---|
| `GET /vagas/`, `GET /vagas/{id}`, `GET /empresas/`, `GET /empresas/{id}` | públicos | exigem login |
| `GET/POST/PUT /candidatos/...` | públicos | exigem login; lista filtrada por perfil; item não permitido → 403 |
| `GET /candidaturas/` | qualquer logado via todas | lista filtrada por perfil |
| `POST /candidaturas/` | qualquer candidato/vaga | visualizador só para o próprio candidato, em vaga aberta, sempre `pendente`; recrutador só em vagas dele; duplicada → 400 |
| `PUT /candidaturas/{id}/status` | qualquer recrutador | admin ou o recrutador responsável pela vaga |
| `POST /auth/registro` | criava candidato sem vínculo | cria candidato vinculado (`usuario_id`) |
| `PUT /vagas/{id}` | zerava campos não enviados | atualiza só os campos enviados; `beneficios_nomes`/`requisitos_lista`, se enviados, substituem as listas |
| `DELETE /vagas/{id}`, `DELETE /candidatos/{id}` | erro 500 se houvesse candidaturas | removem as candidaturas junto |
| `CandidatoResponse` | — | novo campo `usuario_id` (conta vinculada; `null` se cadastrado pelo admin) |
| Novos | — | `GET/PUT /candidatos/me`, `POST /chat`, `GET /dashboard/resumo` |

Erros seguem o formato padrão do FastAPI: `{"detail": "mensagem"}`.

---

## Auth

### `POST /auth/registro`
Cria uma conta de candidato (perfil `visualizador`) e retorna o token JWT. Também cria o cadastro de candidato **já
vinculado** à conta (`candidatos.usuario_id`). Se já existir um candidato com o mesmo e-mail (cadastrado pelo admin),
ele **não** é vinculado automaticamente (não há verificação de e-mail; vincular exporia dados de outra pessoa) — a
agência resolve editando ou removendo o cadastro antigo.

**Body:**
```json
{
  "nome": "João Silva",
  "email": "joao@email.com",
  "senha": "minimo6chars"
}
```

**Resposta 200:**
```json
{
  "access_token": "eyJ...",
  "token_type": "bearer",
  "usuario": { "id": 1, "nome": "João Silva", "email": "joao@email.com", "perfil": "visualizador" }
}
```

---

### `POST /auth/login`
Login com email e senha (form-urlencoded).

**Body (form):** `username=joao@email.com&password=senha`

**Resposta 200:** igual ao registro.

---

### `GET /auth/me` 🔒
Retorna os dados do usuário autenticado.

---

### `GET /auth/usuarios` 🔒 (admin)
Lista todos os usuários do sistema.

---

### `POST /auth/usuarios` 🔒 (admin)
Cria um usuário com qualquer perfil.

**Body:**
```json
{
  "nome": "Maria Recrutadora",
  "email": "maria@empresa.com",
  "senha": "senha123",
  "perfil": "recrutador"
}
```

---

### `DELETE /auth/usuarios/{id}` 🔒 (admin)
Exclui um usuário. Não é possível excluir a si mesmo nem o último admin. As vagas do usuário ficam sem recrutador e o
cadastro de candidato vinculado (se houver) fica sem conta.

---

### `GET /auth/recrutadores` 🔒
Lista usuários com perfil `admin` ou `recrutador`. Acessível a qualquer usuário autenticado — usado nos formulários de seleção de responsável.

---

## Vagas

### `GET /vagas/` 🔒
Lista vagas com filtros opcionais via query params.

| Parâmetro | Tipo | Valores |
|---|---|---|
| `modalidade` | string | `presencial`, `remoto`, `hibrido` |
| `tipo_contrato` | string | `CLT`, `PJ`, `temporario`, `estagio` |
| `vaga_pcd` | bool | `true`, `false` |
| `status` | string | `aberta`, `encerrada` |
| `recrutador_id` | int | ID do usuário recrutador |
| `empresa_id` | int | ID da empresa (novo na v2) |

**Resposta:** array de `VagaResponse`. Todas as vagas são visíveis a qualquer usuário logado.

---

### `POST /vagas/` 🔒 (recrutador+)
Cria uma nova vaga com benefícios e requisitos.

**Body:**
```json
{
  "titulo": "Desenvolvedor Backend",
  "local": "São Paulo, SP",
  "descricao": "Responsável pelo desenvolvimento da API...",
  "salario": 12000.00,
  "modalidade": "remoto",
  "tipo_contrato": "CLT",
  "publico_alvo": "ambos",
  "vaga_pcd": false,
  "status": "aberta",
  "quantidade_vagas": 2,
  "empresa_id": 1,
  "recrutador_id": 3,
  "beneficios_nomes": ["Vale Refeição", "Plano de Saúde"],
  "requisitos_lista": [
    { "descricao": "Python", "nivel": "obrigatorio" },
    { "descricao": "Docker", "nivel": "desejavel" }
  ]
}
```

---

### `GET /vagas/{id}` 🔒
Retorna detalhes completos de uma vaga, incluindo empresa, recrutador, benefícios e requisitos.

---

### `PUT /vagas/{id}` 🔒 (recrutador+)
Atualiza os campos **enviados** no JSON (os ausentes ficam como estão). Ao mudar o status para `encerrada`,
`data_fechamento` é preenchido automaticamente se não fornecido. Se `beneficios_nomes` ou `requisitos_lista` forem
enviados, substituem as listas atuais da vaga. Empresa inexistente → 404; `recrutador_id` sem perfil de recrutador → 400.

---

### `PATCH /vagas/{id}/recrutador` 🔒 (recrutador+)
Atribui ou reatribui o recrutador responsável pela vaga.

**Body:** `{ "recrutador_id": 3 }` — use `null` para remover o responsável.

Retorna erro 400 se o usuário indicado não tiver perfil `admin` ou `recrutador`.

---

### `DELETE /vagas/{id}` 🔒 (recrutador+)
Exclui uma vaga e as candidaturas dela. Retorna 204 sem corpo.

---

## Empresas

### `GET /empresas/` 🔒
Lista todas as empresas.

### `POST /empresas/` 🔒 (recrutador+)
Cria uma empresa. O campo `cnpj` é opcional. (O backend sempre permitiu admin e recrutador; a documentação antiga
dizia só admin.)

**Body:**
```json
{
  "nome": "Google Brasil",
  "cnpj": "06.990.590/0001-23",
  "setor": "Tecnologia",
  "cidade": "São Paulo",
  "estado": "SP",
  "descricao": "Subsidiária brasileira do Google."
}
```

### `GET /empresas/{id}` 🔒
### `PUT /empresas/{id}` 🔒 (recrutador+)
### `DELETE /empresas/{id}` 🔒 (recrutador+)
Remove a empresa e, em cascata, as vagas, candidaturas e vínculos dela.

---

## Candidatos

> Dados pessoais (LGPD). Admin vê todos; recrutador vê os candidatos inscritos nas vagas dele; o candidato vê só o
> próprio cadastro (`usuario_id` = id da conta).

### `GET /candidatos/` 🔒
Lista os candidatos **visíveis ao perfil** (admin: todos; recrutador: inscritos nas vagas dele; visualizador: lista
com só o próprio cadastro, ou vazia).

### `GET /candidatos/me` 🔒
Cadastro de candidato vinculado à conta logada. **404** se ainda não houver.

### `PUT /candidatos/me` 🔒
Atualiza o próprio cadastro (body igual ao `POST`). Se o visualizador ainda não tiver cadastro, cria um já vinculado.
O e-mail do cadastro é sempre o da conta (o campo `email` enviado é ignorado).

### `POST /candidatos/` 🔒 (admin ou visualizador)
Admin: cadastra qualquer candidato (sem conta vinculada). Visualizador: cria o **próprio** cadastro, vinculado e com o
e-mail da conta (400 se já tiver um). Recrutador → 403. E-mail repetido → 400.

**Body:**
```json
{
  "nome": "Ana Lima",
  "email": "ana@email.com",
  "telefone": "11912340001",
  "cidade": "São Paulo",
  "estado": "SP",
  "data_nascimento": "1995-03-15"
}
```

**Resposta (`CandidatoResponse`):** os campos acima + `id`, `curriculo_path` (nome do arquivo, ou `null`) e
`usuario_id` (conta vinculada, ou `null`).

### `GET /candidatos/{id}` 🔒
Admin, o dono do cadastro ou recrutador de uma vaga em que o candidato se inscreveu. Caso contrário → 403.

### `PUT /candidatos/{id}` 🔒 (admin ou dono)
Admin edita qualquer cadastro; o dono edita o próprio (sem trocar o e-mail). Recrutador → 403.

### `DELETE /candidatos/{id}` 🔒 (admin)
Remove o candidato, as candidaturas dele e o arquivo do currículo.

---

### `POST /candidatos/{id}/curriculo` 🔒 (admin ou dono)
Upload do currículo do candidato. Substitui (e apaga) o arquivo anterior automaticamente.

**Content-Type:** `multipart/form-data` — campo `file` (PDF, DOCX ou DOC, até **10 MB**).

**Resposta 200:** `CandidatoResponse` com `curriculo_path` preenchido (nome do arquivo/blob, ex.:
`candidato_5_1a2b3c4d.pdf`). Em produção o arquivo vai para o Azure Blob Storage (container privado).

---

### `GET /candidatos/{id}/curriculo` 🔒
Download do currículo — mesmas regras de `GET /candidatos/{id}`. O arquivo passa sempre pelo backend (o blob não é
público).

**Resposta:** arquivo binário com `Content-Disposition: attachment` (header exposto ao navegador via CORS).

---

## Candidaturas

### `GET /candidaturas/` 🔒
Lista as candidaturas **visíveis ao perfil** (admin: todas; recrutador: das vagas dele; visualizador: as próprias).
Filtros: `vaga_id`, `candidato_id`, `status`.

### `GET /candidaturas/{id}` 🔒
Mesmas regras da lista; caso contrário → 403.

### `POST /candidaturas/` 🔒
Inscreve um candidato em uma vaga. Status inicial: `pendente`.

**Body:** `{ "candidato_id": 5, "vaga_id": 2 }`

- visualizador: só com o próprio `candidato_id`, só em vaga `aberta`; `status`/`data_candidatura` enviados são ignorados;
- recrutador: em vagas sob responsabilidade dele; admin: qualquer uma;
- vaga ou candidato inexistente → 404; candidato já inscrito na vaga → 400.

### `PUT /candidaturas/{id}/status` 🔒 (admin ou recrutador da vaga)
Atualiza o status. **Valores:** `pendente` · `em_analise` · `aprovado` · `reprovado`

**Body:** `{ "status": "em_analise" }`

---

## Chat (assistente)

### `POST /chat` 🔒
Assistente por palavras-chave (antes rodava dentro do Streamlit, em `_responder_chatbot`). Mesmas palavras-chave e
textos da v1; os dados vêm da camada de serviços com o usuário logado, então o chat respeita as permissões:
o candidato vê só as próprias candidaturas e não consulta candidatos; o recrutador vê os das vagas dele.
O contrato não deve mudar quando o motor virar LangChain (Fase 3).

**Body:** `{ "mensagem": "vagas remotas" }` (1 a 1000 caracteres)

**Resposta 200:**
```json
{
  "resposta": "Encontrei **3** vaga(s):\n_Clique em **Ver vaga** para abrir os detalhes._",
  "vagas": [ { "id": 9, "titulo": "Analista de Marketing", "empresa": { "nome": "Natura" }, "...": "..." } ]
}
```

- `resposta`: texto em Markdown.
- `vagas`: até 10 itens no mesmo formato de `GET /vagas/` (`VagaResponse`), para os cards clicáveis; lista vazia quando
  a pergunta não é sobre vagas.
- Atalhos usados na tela: "vagas abertas", "vagas remotas", "vagas pcd", "vagas CLT", "vagas PJ", "estágio",
  "candidaturas pendentes", "candidaturas aprovadas", "resumo geral".

---

## Dashboard

### `GET /dashboard/resumo` 🔒 (admin ou recrutador)
Agregados do dashboard, calculados no backend (na v1 o Streamlit calculava no navegador). Visualizador → 403.

| Parâmetro | Tipo | Observação |
|---|---|---|
| `recrutador_id` | int | Admin: filtra por recrutador. Recrutador: sempre as **próprias** vagas (pedir outro id → 403) |
| `status` | string | `aberta`, `encerrada` |
| `modalidade` | string | `presencial`, `remoto`, `hibrido` |
| `empresa_id` | int | ID da empresa |

**Resposta 200 (resumida):**
```json
{
  "filtros": { "recrutador_id": null, "status": null, "modalidade": null, "empresa_id": null },
  "kpis": {
    "total_vagas": 30, "vagas_abertas": 29, "vagas_encerradas": 1, "posicoes_disponiveis": 65,
    "vagas_pcd": 0, "sem_recrutador": 0, "abertas_mais_30_dias": 29
  },
  "candidaturas": { "total": 90, "pendente": 20, "em_analise": 25, "aprovado": 22, "reprovado": 23 },
  "por_recrutador": [ { "recrutador_id": 3, "nome": "Sara", "quantidade": 6 } ],
  "por_modalidade": [ { "chave": "presencial", "quantidade": 17 } ],
  "por_contrato": [ { "chave": "CLT", "quantidade": 30 } ],
  "por_empresa": [ { "empresa_id": 1, "nome": "Ambev", "quantidade": 2 } ],
  "salario_medio_por_setor": [ { "setor": "Fintech", "media": 9876.5, "quantidade": 2 } ],
  "vagas_em_atraso": [
    { "id": 1, "titulo": "Analista de RH", "empresa": "Ambev", "modalidade": "presencial",
      "dias_aberta": 240, "recrutador": "Juliana" }
  ],
  "clientes": { "ativos": 15, "mais_vagas": { "nome": "Ambev", "quantidade": 2 }, "sem_retorno": 0 }
}
```

- `por_*` vêm ordenados do maior para o menor; `por_empresa` traz as 8 primeiras; `vagas_em_atraso`, as 15 vagas
  abertas há mais tempo (`dias_aberta` contado a partir de `data_abertura`). Alerta visual da v1: ≥ 30 dias.
- `candidaturas` conta as candidaturas das vagas do recorte filtrado.
- `clientes`: empresas com vagas abertas (`ativos`), a com mais vagas abertas e quantas têm vaga aberta sem recrutador.
- As chaves de modalidade/contrato são os valores dos enums; os rótulos ("Presencial", "Estágio"...) ficam no frontend.

---

## Enums

| Enum | Valores |
|---|---|
| `modalidade` | `presencial` · `remoto` · `hibrido` |
| `tipo_contrato` | `CLT` · `PJ` · `temporario` · `estagio` |
| `publico_alvo` | `ambos` · `masculino` · `feminino` |
| `status` (vaga) | `aberta` · `encerrada` |
| `nivel` (requisito) | `obrigatorio` · `desejavel` |
| `status` (candidatura) | `pendente` · `em_analise` · `aprovado` · `reprovado` |
| `perfil` | `admin` · `recrutador` · `visualizador` |
