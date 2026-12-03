"""Erros de negócio, independentes do FastAPI (o main.py converte em HTTP)."""


class ErroDeNegocio(Exception):
    status_http = 400

    def __init__(self, mensagem: str):
        super().__init__(mensagem)
        self.mensagem = mensagem


class RequisicaoInvalida(ErroDeNegocio):
    status_http = 400


class NaoAutenticado(ErroDeNegocio):
    status_http = 401


class SemPermissao(ErroDeNegocio):
    status_http = 403


class NaoEncontrado(ErroDeNegocio):
    status_http = 404
