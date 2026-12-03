from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import auth, models
from app.database import get_db
from app.schemas import ChatPergunta, ChatResposta
from app.services import chat_service

router = APIRouter()


@router.post("", response_model=ChatResposta)
def conversar(
    pergunta: ChatPergunta,
    db: Session = Depends(get_db),
    atual: models.Usuario = Depends(auth.get_usuario_atual),
):
    """Assistente por palavras-chave. Responde só com o que o perfil do usuário pode ver."""
    r = chat_service.responder(db, atual, pergunta.mensagem)
    return {"resposta": r.resposta, "vagas": r.vagas}
