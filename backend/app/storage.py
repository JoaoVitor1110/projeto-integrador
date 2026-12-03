"""Armazenamento de arquivos (currículos).

Interface única com três operações — ``salvar``, ``baixar`` e ``remover`` — e duas
implementações escolhidas pelas variáveis de ambiente:

- **Azure Blob Storage** quando ``AZURE_STORAGE_CONNECTION_STRING`` está definida
  (container em ``AZURE_STORAGE_CONTAINER``, padrão ``curriculos``; o container é
  privado e o download passa sempre pelo backend, que confere o login);
- **disco local** caso contrário (desenvolvimento, testes e a v1 na Hostinger), na
  pasta ``UPLOAD_DIR`` (padrão ``backend/uploads/curriculos``, que no container
  Docker é ``/app/uploads/curriculos`` — o mesmo lugar da v1).

O banco guarda só o **nome** do arquivo/blob em ``candidatos.curriculo_path``.
Registros antigos da v1 guardam o caminho absoluto; o disco local usa só o nome
final do caminho, então continuam funcionando (e ninguém escapa da pasta com ``..``).
"""
import os
from functools import lru_cache
from pathlib import Path
from typing import Protocol

BACKEND_DIR = Path(__file__).resolve().parents[1]
PASTA_LOCAL_PADRAO = BACKEND_DIR / "uploads" / "curriculos"
CONTAINER_PADRAO = "curriculos"


class ArquivoNaoEncontrado(Exception):
    """O arquivo pedido não existe no armazenamento."""


class Armazenamento(Protocol):
    def salvar(self, nome: str, dados: bytes, content_type: str) -> str:
        """Grava o arquivo e devolve o nome a guardar no banco."""

    def baixar(self, nome: str) -> bytes:
        """Lê o arquivo; lança ArquivoNaoEncontrado se não existir."""

    def remover(self, nome: str) -> None:
        """Apaga o arquivo; não faz nada se ele não existir."""


def _nome_seguro(nome: str) -> str:
    base = os.path.basename(nome.replace("\\", "/"))
    if not base or base in (".", ".."):
        raise ArquivoNaoEncontrado(nome)
    return base


class ArmazenamentoLocal:
    def __init__(self, pasta: str | os.PathLike):
        self.pasta = Path(pasta)

    def _caminho(self, nome: str) -> Path:
        return self.pasta / _nome_seguro(nome)

    def salvar(self, nome: str, dados: bytes, content_type: str) -> str:
        self.pasta.mkdir(parents=True, exist_ok=True)
        caminho = self._caminho(nome)
        caminho.write_bytes(dados)
        return caminho.name

    def baixar(self, nome: str) -> bytes:
        caminho = self._caminho(nome)
        if not caminho.is_file():
            raise ArquivoNaoEncontrado(nome)
        return caminho.read_bytes()

    def remover(self, nome: str) -> None:
        try:
            self._caminho(nome).unlink(missing_ok=True)
        except ArquivoNaoEncontrado:
            pass


class ArmazenamentoBlob:
    """Azure Blob Storage. ``container_client`` pode ser injetado (testes)."""

    def __init__(self, connection_string: str | None = None, container: str = CONTAINER_PADRAO,
                 container_client=None):
        if container_client is None:
            from azure.core.exceptions import ResourceExistsError
            from azure.storage.blob import BlobServiceClient

            servico = BlobServiceClient.from_connection_string(connection_string)
            container_client = servico.get_container_client(container)
            try:
                container_client.create_container()  # privado por padrão
            except ResourceExistsError:
                pass
        self.container = container_client

    def salvar(self, nome: str, dados: bytes, content_type: str) -> str:
        from azure.storage.blob import ContentSettings

        nome = _nome_seguro(nome)
        self.container.upload_blob(
            name=nome, data=dados, overwrite=True,
            content_settings=ContentSettings(content_type=content_type),
        )
        return nome

    def baixar(self, nome: str) -> bytes:
        from azure.core.exceptions import ResourceNotFoundError

        try:
            return self.container.download_blob(_nome_seguro(nome)).readall()
        except ResourceNotFoundError as exc:
            raise ArquivoNaoEncontrado(nome) from exc

    def remover(self, nome: str) -> None:
        from azure.core.exceptions import ResourceNotFoundError

        try:
            self.container.delete_blob(_nome_seguro(nome))
        except (ResourceNotFoundError, ArquivoNaoEncontrado):
            pass


def criar_armazenamento() -> Armazenamento:
    conexao = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
    if conexao:
        return ArmazenamentoBlob(conexao, os.getenv("AZURE_STORAGE_CONTAINER") or CONTAINER_PADRAO)
    return ArmazenamentoLocal(os.getenv("UPLOAD_DIR") or PASTA_LOCAL_PADRAO)


@lru_cache(maxsize=1)
def get_armazenamento() -> Armazenamento:
    """Instância única por processo (dependência do FastAPI; pode ser sobrescrita nos testes)."""
    return criar_armazenamento()
