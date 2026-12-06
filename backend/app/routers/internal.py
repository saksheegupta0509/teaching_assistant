
import hmac

import httpx
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Header,
    HTTPException,
    UploadFile,
)
from fastapi.responses import Response

from app.config import get_settings
from app.models.schemas import (
    LiveLectureStartRequest,
    LiveChunkRequest,
    GeneralKnowledgeRequest,
    ChatQuestionRequest,
)

router = APIRouter(prefix="/api/internal", tags=["internal"])

# ContextAI's existing public endpoints run on this same backend.
CONTEXTAI_SELF_URL = "http://127.0.0.1:8001"


async def verify_internal_key(
    x_internal_api_key: str | None = Header(default=None),
):
    settings = get_settings()

    if not settings.internal_api_key:
        raise HTTPException(
            status_code=503,
            detail="Internal API key is not configured",
        )

    if not x_internal_api_key or not hmac.compare_digest(
        x_internal_api_key,
        settings.internal_api_key,
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid internal API key",
        )


async def forward_request(method: str, path: str, **kwargs):
    try:
        async with httpx.AsyncClient(
            base_url=CONTEXTAI_SELF_URL,
            timeout=120.0,
        ) as client:
            upstream = await client.request(method, path, **kwargs)

        return Response(
            content=upstream.content,
            status_code=upstream.status_code,
            media_type=upstream.headers.get("content-type"),
        )

    except httpx.RequestError:
        raise HTTPException(
            status_code=503,
            detail="Could not reach the ContextAI API",
        )


@router.post("/lecture/live/start")
async def start_live_lecture(
    payload: LiveLectureStartRequest,
    _: None = Depends(verify_internal_key),
):
    return await forward_request(
        "POST",
        "/api/lecture/live/start",
        json=payload.model_dump(),
    )


@router.post("/lecture/live/{lecture_id}/chunk")
async def add_live_text_chunk(
    lecture_id: str,
    payload: LiveChunkRequest,
    _: None = Depends(verify_internal_key),
):
    return await forward_request(
        "POST",
        f"/api/lecture/live/{lecture_id}/chunk",
        json=payload.model_dump(),
    )


@router.post("/lecture/live/{lecture_id}/audio-chunk")
async def add_live_audio_chunk(
    lecture_id: str,
    start: float = Form(...),
    end: float = Form(...),
    file: UploadFile = File(...),
    _: None = Depends(verify_internal_key),
):
    audio_bytes = await file.read()

    return await forward_request(
        "POST",
        f"/api/lecture/live/{lecture_id}/audio-chunk",
        data={"start": str(start), "end": str(end)},
        files={
            "file": (
                file.filename or "audio.webm",
                audio_bytes,
                file.content_type or "application/octet-stream",
            )
        },
    )


@router.post("/lecture/live/{lecture_id}/stop")
async def stop_live_lecture(
    lecture_id: str,
    _: None = Depends(verify_internal_key),
):
    return await forward_request(
        "POST",
        f"/api/lecture/live/{lecture_id}/stop",
    )


@router.patch("/lecture/{lecture_id}/general-knowledge")
async def update_general_knowledge(
    lecture_id: str,
    payload: GeneralKnowledgeRequest,
    _: None = Depends(verify_internal_key),
):
    return await forward_request(
        "PATCH",
        f"/api/lecture/{lecture_id}/general-knowledge",
        json=payload.model_dump(),
    )


@router.post("/chat/ask")
async def ask_question(
    payload: ChatQuestionRequest,
    _: None = Depends(verify_internal_key),
):
    return await forward_request(
        "POST",
        "/api/chat/ask",
        json=payload.model_dump(),
    )


@router.get("/chat/{lecture_id}/history")
async def get_chat_history(
    lecture_id: str,
    session_id: str = "default",
    _: None = Depends(verify_internal_key),
):
    return await forward_request(
        "GET",
        f"/api/chat/{lecture_id}/history",
        params={"session_id": session_id},
    )
