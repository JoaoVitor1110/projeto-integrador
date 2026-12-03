"""Configuração do Gunicorn (produção — Azure App Service).

O Gunicorn lê este arquivo sozinho quando é iniciado na pasta do backend, então o
Startup Command do App Service pode ser só:

    gunicorn -w 2 -k uvicorn.workers.UvicornWorker app.main:app --bind 0.0.0.0:8000

Opções da linha de comando têm prioridade sobre as daqui.
"""
import os

# Na primeira subida cada worker roda migrações + seed (um de cada vez, com trava).
# O padrão de 30 s poderia matar o segundo worker enquanto ele espera a vez.
timeout = int(os.getenv("GUNICORN_TIMEOUT", "120"))

# Mostra cada requisição e os erros no Log stream do App Service
accesslog = "-"
errorlog = "-"
