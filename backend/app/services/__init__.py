"""Camada de serviços: regras de negócio e de permissão.

Cada função recebe a sessão do banco e o **usuário atual** e aplica ali as regras
de perfil (admin / recrutador / visualizador). Os routers só traduzem HTTP ↔
serviço. Na Fase 3, as ferramentas do LangChain chamarão estas mesmas funções e
herdarão as mesmas permissões — autorização é sempre código, nunca a LLM.

Erros de negócio são exceções de ``app.services.erros`` (sem dependência do
FastAPI); o ``main.py`` converte cada uma no status HTTP correspondente.
"""
