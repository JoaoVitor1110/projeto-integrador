# Instruções do projeto — Agência de Empregos v2

Este arquivo é lido automaticamente pelo Claude Code em qualquer sessão (local ou na nuvem).
Ele registra as instruções que o dono do projeto já passou. Não reabra decisões registradas aqui.

## Contexto

- Projeto Integrador UC6 — Técnico em IA, SENAC Lapa Tito. Entrega final em **janeiro/2027**.
- Migração da v1 (FastAPI + SQLite na Hostinger, frontend Streamlit) para a **v2 na Azure**
  (assinatura de estudante do SENAC) com frontend **React novo**.
- **Design aprovado:** `docs/superpowers/specs/2026-11-25-migracao-azure-v2-design.md` — leia antes de mudar código.
- Resumo da última passagem de sessão: `docs/superpowers/handoff-2026-12-03.md`.
- O dono é **iniciante em Azure**: o objetivo dele é aprender a criar e conectar os serviços. Explique cada passo em
  linguagem simples (o que é, por que, onde clicar, como saber que deu certo). Responda em **português**.

## Como trabalhamos (git)

- **Trabalhar direto na `main`, só com commits** (decisão do dono, 2026-12-03). Sem branches de feature nem PRs.
- Commits pequenos e com mensagem clara (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`).
- Antes de cada push: `git pull --rebase origin main`. Nunca `push --force`, nunca reescrever histórico.
- Há mais de uma sessão/agente commitando ao mesmo tempo (ex.: agente do backend na nuvem + sessão local na Azure).
  Faça `git add` só dos arquivos que você mudou — nunca `git add -A` em cima do trabalho de outro.
- A versão antiga está no commit `7f2f53d` (tag `v1-legado`).
- **Cuidado:** push na `main` também redeploya a v1 (EasyPanel/Hostinger e Streamlit Cloud). O backend precisa continuar
  subindo sem as variáveis da Azure (SQLite + disco local).

## Documentação — sempre em paralelo

- **Toda mudança de código atualiza a documentação correspondente no mesmo commit** (ou no commit seguinte, nunca depois).
- **Continuar a documentação existente, não recriar:**
  - `DOCUMENTACAO.md` — documento acadêmico (ABNT). Manter a estrutura de seções; citar a v1 como histórico.
  - `README.md` — visão geral, stack, instalação local, variáveis de ambiente.
  - `docs/arquitetura.md` — arquitetura, camadas, deploy.
  - `docs/api.md` — todos os endpoints (incluindo mudanças de contrato por causa das permissões).
  - `docs/azure-passo-a-passo.md` — guia para leigo de cada serviço Azure. **Atualize a cada passo feito no portal**,
    com o que foi realmente clicado/escolhido (sem segredos).
- Escreva em português.

## Divisão do trabalho atual

- **Sessão na nuvem:** agente arquitetando e implementando o backend (seção 6 do design: camada `app/services/`,
  Alembic, permissões/LGPD, storage de currículo com Blob, `POST /chat`, `GET /dashboard/resumo`).
- **Sessão local com Chrome:** guiar o dono no portal da Azure (Resource Group, orçamento, PostgreSQL, Storage,
  App Service, Static Web Apps), registrando tudo em `docs/azure-passo-a-passo.md`. Depois: frontend React.
- Se você for a sessão local, não mexa em `backend/` sem antes dar `git pull` — o agente da nuvem está trabalhando lá.

## Azure — regras

- Tudo num Resource Group `rg-agencia-empregos`, na **mesma região permitida** pela assinatura
  (Policy → Assignments → "Allowed resource deployment regions").
- Orçamento com alertas em US$ 50 e US$ 80. Planos: Static Web Apps Free, App Service Linux B1,
  PostgreSQL Flexible Server Burstable B1ms (32 GB, extensão `VECTOR` permitida), Storage Account Standard LRS.
- Deploy a partir da `main`.
- **Segredos nunca vão para o repositório** (nem em `.md`). Ficam nas variáveis do App Service / segredos do GitHub.
  Variáveis do backend: `DATABASE_URL`, `SECRET_KEY`, `CORS_ORIGINS`, `ADMIN_EMAIL`, `ADMIN_SENHA`, `ADMIN_NOME`,
  `AZURE_STORAGE_CONNECTION_STRING`, `AZURE_STORAGE_CONTAINER`. Frontend: `VITE_API_URL`.
- Antes de criar algo pago, diga o custo aproximado ao dono.

## Regras técnicas

- Backend: FastAPI + SQLAlchemy + Alembic. Manter compatibilidade com SQLite (testes e dev) e PostgreSQL (produção).
- Autorização é **sempre** código (JWT + perfil), nunca a LLM. Dados de candidatos são pessoais (LGPD).
- Frontend: React + Vite + Tailwind v4 + shadcn/ui + Cult UI + Motion, React Router, TanStack Query, Recharts.
- Chatbot com LLM/RAG/LangChain e dashboard diretoria × operacional: fases seguintes, com design próprio.
- **Chatbot 100% Azure (decisão do dono, 2026-12-03):** LLM `gpt-4o-mini` e embeddings `text-embedding-3-small` no
  **Azure OpenAI**; vetores no mesmo PostgreSQL com **pgvector**; LangChain rodando no App Service. Antes de codar,
  conferir a cota (Azure for Students ≈ 1K TPM). Plano B, ainda na Azure: Ollama numa VM ligada só quando necessário.
  Nada de Gemini.

## Comandos

```bash
# testes do backend
cd backend && SECRET_KEY=teste pytest -q
# backend local
cd backend && SECRET_KEY=dev uvicorn app.main:app --reload
# frontend
cd frontend && npm install && npm run dev
```
