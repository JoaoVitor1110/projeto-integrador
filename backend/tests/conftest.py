import pytest

from tests.apoio import recriar_banco


@pytest.fixture(autouse=True)
def limpar_bd():
    recriar_banco()
