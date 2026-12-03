"""Armazenamento de currículos: disco local e Blob (com cliente falso)."""
import pytest

from app import storage
from app.storage import ArmazenamentoBlob, ArmazenamentoLocal, ArquivoNaoEncontrado


def test_local_salvar_baixar_remover(tmp_path):
    arm = ArmazenamentoLocal(tmp_path / "curriculos")
    nome = arm.salvar("candidato_1_abc.pdf", b"%PDF-1.4 teste", "application/pdf")
    assert nome == "candidato_1_abc.pdf"
    assert arm.baixar(nome) == b"%PDF-1.4 teste"
    arm.remover(nome)
    with pytest.raises(ArquivoNaoEncontrado):
        arm.baixar(nome)
    arm.remover(nome)  # remover de novo não quebra


def test_local_aceita_caminho_absoluto_da_v1(tmp_path):
    arm = ArmazenamentoLocal(tmp_path)
    arm.salvar("candidato_2_x.docx", b"doc", "application/msword")
    assert arm.baixar(f"/app/uploads/curriculos/candidato_2_x.docx") == b"doc"


def test_local_nao_sai_da_pasta(tmp_path):
    pasta = tmp_path / "curriculos"
    (tmp_path / "segredo.txt").write_text("nao")
    arm = ArmazenamentoLocal(pasta)
    with pytest.raises(ArquivoNaoEncontrado):
        arm.baixar("../segredo.txt")
    assert arm.salvar("../../fora.pdf", b"x", "application/pdf") == "fora.pdf"
    assert (pasta / "fora.pdf").exists()


class _BlobFalso:
    def __init__(self, dados):
        self._dados = dados

    def readall(self):
        return self._dados


class _ContainerFalso:
    def __init__(self):
        self.blobs = {}

    def upload_blob(self, name, data, overwrite, content_settings):
        assert overwrite is True
        self.blobs[name] = (data, content_settings.content_type)

    def download_blob(self, name):
        from azure.core.exceptions import ResourceNotFoundError
        if name not in self.blobs:
            raise ResourceNotFoundError("não existe")
        return _BlobFalso(self.blobs[name][0])

    def delete_blob(self, name):
        from azure.core.exceptions import ResourceNotFoundError
        if name not in self.blobs:
            raise ResourceNotFoundError("não existe")
        del self.blobs[name]


def test_blob_salvar_baixar_remover():
    container = _ContainerFalso()
    arm = ArmazenamentoBlob(container_client=container)
    nome = arm.salvar("candidato_3_y.pdf", b"pdf", "application/pdf")
    assert container.blobs[nome] == (b"pdf", "application/pdf")
    assert arm.baixar(nome) == b"pdf"
    arm.remover(nome)
    arm.remover(nome)
    with pytest.raises(ArquivoNaoEncontrado):
        arm.baixar(nome)


def test_escolha_pela_variavel_de_ambiente(monkeypatch, tmp_path):
    monkeypatch.delenv("AZURE_STORAGE_CONNECTION_STRING", raising=False)
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    arm = storage.criar_armazenamento()
    assert isinstance(arm, ArmazenamentoLocal) and arm.pasta == tmp_path

    criados = {}

    class _BlobSpy(ArmazenamentoBlob):
        def __init__(self, conexao, container):
            criados["args"] = (conexao, container)

    monkeypatch.setattr(storage, "ArmazenamentoBlob", _BlobSpy)
    monkeypatch.setenv("AZURE_STORAGE_CONNECTION_STRING", "DefaultEndpointsProtocol=https;AccountName=x")
    monkeypatch.setenv("AZURE_STORAGE_CONTAINER", "curriculos")
    assert isinstance(storage.criar_armazenamento(), _BlobSpy)
    assert criados["args"] == ("DefaultEndpointsProtocol=https;AccountName=x", "curriculos")
