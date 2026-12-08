from datetime import datetime, timezone
import httpx

from app.core.config import settings

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.conversation import Conversation, AssistantMessage
from app.services.dataset_service import get_dataset
from app.services.dataset_analysis_service import analyze_csv
from app.services.upload_service import get_file_path


router = APIRouter()


class AssistantRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    dataset_id: int | None = None
    conversation_id: int | None = None


class ConversationCreate(BaseModel):
    title: str = Field(default="New chat", min_length=1, max_length=160)


class ConversationRename(BaseModel):
    title: str = Field(min_length=1, max_length=160)


def _owned_conversation(db: Session, conversation_id: int, user_id: int):
    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id,
        Conversation.user_id == user_id,
    ).first()
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return conversation


def _message_dict(message: AssistantMessage):
    return {
        "id": message.id,
        "role": message.role,
        "content": message.content,
        "dataset_id": message.dataset_id,
        "created_at": message.created_at,
    }


def _ask_openrouter(messages: list[dict]) -> str:
    if not settings.OPENROUTER_API_KEY:
        raise HTTPException(status_code=503, detail="AI provider is not configured.")

    try:
        response = httpx.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                "HTTP-Referer": "http://localhost:8000",
                "X-Title": "INDUSTRIA AI",
            },
            json={
                "model": settings.OPENROUTER_MODEL,
                "messages": messages,
                "temperature": 0.7,
            },
            timeout=60.0,
        )
        response.raise_for_status()
        answer = response.json()["choices"][0]["message"]["content"]
        if isinstance(answer, list):
            answer = "\n".join(
                item.get("text", "") for item in answer
                if isinstance(item, dict)
            )
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("Empty AI response")
        return answer.strip()
    except httpx.HTTPStatusError:
        raise HTTPException(
            status_code=502,
            detail="The AI provider could not process the request. Please try again.",
        )
    except (httpx.HTTPError, KeyError, IndexError, ValueError):
        raise HTTPException(
            status_code=502,
            detail="The AI service is temporarily unavailable. Please try again.",
        )


@router.get("/conversations")
def list_conversations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conversations = (
        db.query(Conversation)
        .filter(Conversation.user_id == current_user.id)
        .order_by(Conversation.updated_at.desc())
        .all()
    )
    return {
        "conversations": [
            {
                "id": item.id,
                "title": item.title,
                "created_at": item.created_at,
                "updated_at": item.updated_at,
                "message_count": len(item.messages),
            }
            for item in conversations
        ]
    }


@router.post("/conversations", status_code=status.HTTP_201_CREATED)
def create_conversation(
    payload: ConversationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conversation = Conversation(
        user_id=current_user.id,
        title=payload.title.strip() or "New chat",
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return {
        "id": conversation.id,
        "title": conversation.title,
        "created_at": conversation.created_at,
        "updated_at": conversation.updated_at,
        "messages": [],
    }


@router.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conversation = _owned_conversation(db, conversation_id, current_user.id)
    return {
        "id": conversation.id,
        "title": conversation.title,
        "created_at": conversation.created_at,
        "updated_at": conversation.updated_at,
        "messages": [_message_dict(message) for message in conversation.messages],
    }


@router.patch("/conversations/{conversation_id}")
def rename_conversation(
    conversation_id: int,
    payload: ConversationRename,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conversation = _owned_conversation(db, conversation_id, current_user.id)
    title = payload.title.strip()
    if not title:
        raise HTTPException(status_code=422, detail="Title cannot be empty.")
    conversation.title = title
    conversation.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {"status": "success", "id": conversation.id, "title": conversation.title}


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conversation = _owned_conversation(db, conversation_id, current_user.id)
    db.delete(conversation)
    db.commit()
    return {"status": "success", "deleted_id": conversation_id}


@router.delete("/conversations")
def clear_conversations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    deleted = (
        db.query(Conversation)
        .filter(Conversation.user_id == current_user.id)
        .delete(synchronize_session=False)
    )
    db.commit()
    return {"status": "success", "deleted_count": deleted}


@router.post("/chat")
def assistant_chat(
    request: AssistantRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Every conversation is owned by the authenticated user.
    if request.conversation_id is None:
        title = request.message.strip().replace("\\n", " ")[:60] or "New chat"
        conversation = Conversation(user_id=current_user.id, title=title)
        db.add(conversation)
        db.flush()
    else:
        conversation = _owned_conversation(
            db, request.conversation_id, current_user.id
        )

    if request.dataset_id is None:
        history = (
            db.query(AssistantMessage)
            .filter(AssistantMessage.conversation_id == conversation.id)
            .order_by(AssistantMessage.id.asc())
            .all()
        )
        messages = [{
            "role": "system",
            "content": (
                "You are INDUSTRIA AI, an intelligent industrial data annotation "
                "and quality-assurance assistant. Answer general questions "
                "naturally and help with engineering, electrical systems, "
                "industrial equipment, datasets, AI, machine learning, coding, "
                "and annotation workflows. Be accurate, clear and practical. "
                "Do not claim to have inspected a dataset unless its analysis "
                "has been provided in the conversation."
            ),
        }]
        messages.extend(
            {"role": item.role, "content": item.content}
            for item in history[-16:]
            if item.role in ("user", "assistant")
        )
        messages.append({"role": "user", "content": request.message})

        answer = _ask_openrouter(messages)
        db.add(AssistantMessage(
            conversation_id=conversation.id,
            role="user",
            content=request.message,
            dataset_id=None,
        ))
        db.add(AssistantMessage(
            conversation_id=conversation.id,
            role="assistant",
            content=answer,
            dataset_id=None,
        ))
        conversation.updated_at = datetime.now(timezone.utc)
        db.commit()
        return {
            "status": "success",
            "mode": "general-chat",
            "answer": answer,
            "requires_dataset": False,
            "conversation_id": conversation.id,
        }

    dataset = get_dataset(db, request.dataset_id, current_user.id)
    if dataset is None:
        db.rollback()
        raise HTTPException(status_code=404, detail="Dataset not found.")

    if dataset.data_type != "sensor_data":
        db.rollback()
        raise HTTPException(
            status_code=415,
            detail="The assistant currently supports CSV datasets.",
        )

    try:
        with get_file_path(dataset.stored_filename) as path:
            analysis = analyze_csv(path)
    except FileNotFoundError:
        db.rollback()
        raise HTTPException(
            status_code=404,
            detail="Stored dataset file not found.",
        )
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=422, detail=str(exc))

    overview = analysis["overview"]
    dimensions = analysis["quality_dimensions"]
    metrics = analysis["quality_metrics"]

    # Prepare verified dataset information for the AI.
    analysis_context = {
        "dataset": dataset.original_filename,
        "analysis_scope": analysis["analysis_scope"],
        "overview": overview,
        "quality_dimensions": dimensions,
        "quality_metrics": metrics,
        "columns": analysis["columns"][:100],
        "recommendations": analysis["recommendations"],
        "preview": analysis["preview"],
        "notice": analysis["notice"],
    }

    import json

    dataset_context = json.dumps(
        analysis_context,
        ensure_ascii=True,
        default=str,
    )

    # Load previous messages from this dataset conversation.
    history = (
        db.query(AssistantMessage)
        .filter(
            AssistantMessage.conversation_id == conversation.id,
            AssistantMessage.dataset_id == dataset.id,
        )
        .order_by(AssistantMessage.id.asc())
        .all()
    )

    messages = [{
        "role": "system",
        "content": (
            "You are INDUSTRIA AI, an intelligent industrial data analysis "
            "and quality-assurance assistant. The user has selected a CSV "
            "dataset. Answer their actual question using the supplied "
            "dataset analysis as your evidence.\n\n"
            "Rules:\n"
            "1. Use the supplied dataset facts, column statistics and preview.\n"
            "2. Never invent values, columns, calculations or findings.\n"
            "3. If the requested information is unavailable, explain what "
            "additional data or analysis is needed.\n"
            "4. Distinguish measured dataset facts from suggestions or "
            "inferences.\n"
            "5. Statistical outliers are indicators for review, not "
            "confirmed equipment faults.\n"
            "6. Give clear, practical explanations suitable for industrial "
            "engineering and data-quality work.\n"
            "7. Use previous messages to understand follow-up questions.\n"
            "8. Do not repeat the same general summary unless the user asks "
            "for an overview.\n\n"
            "CURRENT DATASET ANALYSIS (JSON):\n"
            + dataset_context
        ),
    }]

    messages.extend(
        {"role": item.role, "content": item.content}
        for item in history[-12:]
        if item.role in ("user", "assistant")
    )

    messages.append({
        "role": "user",
        "content": request.message,
    })

    answer = _ask_openrouter(messages)

    db.add(AssistantMessage(
        conversation_id=conversation.id,
        role="user",
        content=request.message,
        dataset_id=dataset.id,
    ))
    db.add(AssistantMessage(
        conversation_id=conversation.id,
        role="assistant",
        content=answer,
        dataset_id=dataset.id,
    ))
    conversation.updated_at = datetime.now(timezone.utc)
    db.commit()

    return {
        "status": "success",
        "mode": "dataset-grounded",
        "dataset": {
            "id": dataset.id,
            "name": dataset.original_filename,
        },
        "answer": answer,
        "conversation_id": conversation.id,
        "analysis": {
            "overview": overview,
            "quality_dimensions": dimensions,
            "quality_metrics": metrics,
            "recommendations": analysis["recommendations"],
        },
        "notice": analysis["notice"],
    }
