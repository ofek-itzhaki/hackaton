from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Form, HTTPException, Request, UploadFile

from app.contracts.knowledge import Document, Match, Search, Section
from app.core.dependencies import services
from app.modules.knowledge.embedding import embed

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@router.get("/documents")
def documents(request: Request) -> list[Document]:
    return services(request).knowledge.list()


@router.post("/documents", status_code=201)
async def add(
    request: Request,
    file: UploadFile,
    bg: BackgroundTasks,
    scope: Annotated[str, Form(max_length=60)] = "global",
) -> Document:
    name = Path(file.filename or "").name
    if len(name) > 255 or Path(name).suffix.lower() not in {".txt", ".md", ".csv", ".json"}:
        raise HTTPException(415, "Use UTF-8 TXT, MD, CSV or JSON")
    raw = await file.read(1_048_577)
    if len(raw) > 1_048_576:
        raise HTTPException(413, "Maximum file size is 1 MiB")
    try:
        text = raw.decode("utf-8-sig").strip()
    except UnicodeDecodeError as exc:
        raise HTTPException(422, "UTF-8 text required") from exc
    if not text or "\x00" in text:
        raise HTTPException(422, "Empty or binary document")
    if scope != "global":
        services(request).incidents.get(scope)
    knowledge = services(request).knowledge
    document = knowledge.upload(name, scope, text)
    if document.embedding == "pending":
        bg.add_task(embed, knowledge, [document.id])
    return document


@router.get("/documents/{document_id}/sections")
def sections(request: Request, document_id: str) -> list[Section]:
    return services(request).knowledge.sections(document_id)


@router.delete("/documents/{document_id}", status_code=204)
def delete(request: Request, document_id: str) -> None:
    services(request).knowledge.delete(document_id)


@router.post("/search")
def search(request: Request, query: Search) -> list[Match]:
    return services(request).knowledge.search(query)
