from typing import List
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app import auth, models
from app.database import get_db
from app.schemas import CandidatoCreate, CandidatoResponse
from app.services import candidatos_service
from app.services.candidatos_service import TAMANHO_MAXIMO_CURRICULO
from app.storage import Armazenamento, get_armazenamento

router = APIRouter()
_USUARIO = Depends(auth.get_usuario_atual)


def _content_disposition(nome: str) -> str:
    ascii_nome = nome.encode("ascii", "ignore").decode() or "curriculo"
    return f"attachment; filename=\"{ascii_nome}\"; filename*=UTF-8''{quote(nome)}"


@router.post("/", response_model=CandidatoResponse)
def create_candidato(candidato: CandidatoCreate, db: Session = Depends(get_db), atual: models.Usuario = _USUARIO):
    return candidatos_service.criar(db, atual, candidato)


@router.get("/", response_model=List[CandidatoResponse])
def list_candidatos(db: Session = Depends(get_db), atual: models.Usuario = _USUARIO):
    return candidatos_service.listar(db, atual)


# /me precisa vir antes de /{id}
@router.get("/me", response_model=CandidatoResponse)
def get_meu_candidato(db: Session = Depends(get_db), atual: models.Usuario = _USUARIO):
    return candidatos_service.obter_meu(db, atual)


@router.put("/me", response_model=CandidatoResponse)
def put_meu_candidato(dados: CandidatoCreate, db: Session = Depends(get_db), atual: models.Usuario = _USUARIO):
    return candidatos_service.salvar_meu(db, atual, dados)


@router.get("/{id}", response_model=CandidatoResponse)
def get_candidato(id: int, db: Session = Depends(get_db), atual: models.Usuario = _USUARIO):
    return candidatos_service.obter(db, atual, id)


@router.put("/{id}", response_model=CandidatoResponse)
def update_candidato(id: int, dados: CandidatoCreate, db: Session = Depends(get_db),
                     atual: models.Usuario = _USUARIO):
    return candidatos_service.atualizar(db, atual, id, dados)


@router.delete("/{id}", status_code=204)
def delete_candidato(id: int, db: Session = Depends(get_db), atual: models.Usuario = _USUARIO,
                     armazenamento: Armazenamento = Depends(get_armazenamento)):
    candidatos_service.remover(db, atual, id, armazenamento)


@router.post("/{id}/curriculo", response_model=CandidatoResponse)
def upload_curriculo(
    id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    atual: models.Usuario = _USUARIO,
    armazenamento: Armazenamento = Depends(get_armazenamento),
):
    conteudo = file.file.read(TAMANHO_MAXIMO_CURRICULO + 1)
    return candidatos_service.enviar_curriculo(db, atual, id, conteudo, file.content_type, armazenamento)


@router.get("/{id}/curriculo")
def download_curriculo(
    id: int,
    db: Session = Depends(get_db),
    atual: models.Usuario = _USUARIO,
    armazenamento: Armazenamento = Depends(get_armazenamento),
):
    arquivo = candidatos_service.baixar_curriculo(db, atual, id, armazenamento)
    return Response(
        content=arquivo.conteudo,
        media_type=arquivo.media_type,
        headers={"Content-Disposition": _content_disposition(arquivo.nome_arquivo)},
    )
