from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_chat_service
from app.db.session import get_db
from app.schemas.chat import ChatQueryRequest, ChatQueryResponse, MessageResponse
from app.services.chat_service import ChatQueryError, ChatService, ChatSessionNotFoundError


router = APIRouter()


@router.post("/query", response_model=ChatQueryResponse)
def query_chat(
    payload: ChatQueryRequest,
    db: Session = Depends(get_db),
    chat_service: ChatService = Depends(get_chat_service),
) -> ChatQueryResponse:
    try:
        result = chat_service.query(
            db=db,
            session_id=payload.session_id,
            question=payload.question,
            document_ids=payload.document_ids,
            top_k=payload.top_k,
        )
    except ChatSessionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found") from exc
    except ChatQueryError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc

    return ChatQueryResponse(
        answer=result.answer,
        citations=result.citations,
        supporting_chunks=result.supporting_chunks,
        retrieved_count=result.retrieved_count,
        message=MessageResponse.model_validate(result.message),
    )
