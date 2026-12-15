import os
from pathlib import Path
import re
from threading import Lock
import uuid

import anyio
from fastapi import APIRouter, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse

from api.rate_limiter import chat_rate_limiter, get_client_ip
from api.schemas import (
    ChatRequest,
    ChatResponse,
    CreatedFile,
    FileEntry,
    FilesResponse,
    HealthResponse,
    IndexRequest,
    IndexResponse,
    UploadResponse,
)
from model_routing.model_config import MODEL_CONFIG
from model_routing.model_manager import resolve_api_key
from orchestration.orchestrator import build_graph
from tools.index_tool import index_document
from tools.path_utils import (
    OUTPUT_DIR,
    SAMPLE_FILES_DIR,
    UPLOADS_DIR,
    resolve_allowed_file,
    sanitize_filename,
)

router = APIRouter(prefix="/api", tags=["chatbot"])

ALLOWED_UPLOAD_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".xlsx",
    ".xls",
    ".csv",
    ".txt",
    ".pptx",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
}
INDEXABLE_EXTENSIONS = {".txt", ".pdf", ".docx", ".pptx", ".xlsx"}
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(10 * 1024 * 1024)))

_workflow = None
_workflow_lock = Lock()


def get_workflow():
    """Lazily initialize and cache the compiled LangGraph workflow."""
    global _workflow
    if _workflow is None:
        with _workflow_lock:
            if _workflow is None:
                _workflow = build_graph()
    return _workflow


def _ensure_api_key() -> None:
    try:
        resolve_api_key()
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


def _parse_chunks_added(message: str) -> int:
    match = re.search(r"Chunks added:\s*(\d+)", message)
    return int(match.group(1)) if match else 0


def _list_directory(directory: Path, category: str, include_download_url: bool = False) -> list[FileEntry]:
    if not directory.exists():
        return []
    entries = []
    for item in sorted(directory.iterdir(), key=lambda p: p.name.lower()):
        if item.is_file():
            entries.append(
                FileEntry(
                    name=item.name,
                    category=category,
                    size_bytes=item.stat().st_size,
                    download_url=f"/api/download/{item.name}" if include_download_url else None,
                )
            )
    return entries


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    try:
        resolve_api_key()
        key_ok = True
    except ValueError:
        key_ok = False

    return HealthResponse(
        status="ok",
        api_key_configured=key_ok,
        models=MODEL_CONFIG,
    )


@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(payload: ChatRequest, request: Request) -> ChatResponse:
    chat_rate_limiter.check(get_client_ip(request))
    _ensure_api_key()

    query = payload.query.strip()
    if not query:
        raise HTTPException(status_code=422, detail="Query must not be empty.")

    resolved_file = ""
    if payload.file_path.strip():
        try:
            resolved_file = str(resolve_allowed_file(payload.file_path))
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    thread_id = payload.thread_id.strip() if payload.thread_id and payload.thread_id.strip() else str(uuid.uuid4())
    workflow = get_workflow()

    try:
        result = await anyio.to_thread.run_sync(
            lambda: workflow.invoke(
                {
                    "query": query,
                    "file_path": resolved_file,
                    "verification_attempts": 0,
                },
                config={"configurable": {"thread_id": thread_id}},
            )
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Agent execution failed: {exc}") from exc

    created_files: list[CreatedFile] = []
    for file_str in result.get("created_files", []) or []:
        file_obj = Path(file_str)
        if file_obj.is_file():
            created_files.append(
                CreatedFile(
                    filename=file_obj.name,
                    download_url=f"/api/download/{file_obj.name}",
                    size_bytes=file_obj.stat().st_size,
                )
            )

    return ChatResponse(
        thread_id=thread_id,
        response=str(result.get("response", "")),
        analysis=result.get("analysis", {}) or {},
        model_role=result.get("model_role", ""),
        model_name=result.get("model_name", ""),
        verified=bool(result.get("verified", False)),
        verification_reason=str(result.get("verification_reason", "")),
        verification_attempts=int(result.get("verification_attempts", 0)),
        tools_used=list(result.get("tools_used", []) or []),
        created_files=created_files,
    )


@router.post("/upload", response_model=UploadResponse)
async def upload_file(
    file: UploadFile = File(...),
    index: bool = Query(default=False, description="Also index document into FAISS"),
) -> UploadResponse:
    safe_name = sanitize_filename(file.filename or "upload")
    ext = Path(safe_name).suffix.lower()

    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_UPLOAD_EXTENSIONS))}",
        )

    if index and ext not in INDEXABLE_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"File type '{ext}' cannot be indexed into RAG. Supported for indexing: {', '.join(sorted(INDEXABLE_EXTENSIONS))}",
        )

    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum allowed size of {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.",
        )
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    dest = (UPLOADS_DIR / safe_name).resolve()
    if not dest.is_relative_to(UPLOADS_DIR.resolve()):
        raise HTTPException(status_code=400, detail="Invalid upload filename.")

    dest.write_bytes(content)

    if not index:
        return UploadResponse(
            filename=safe_name,
            file_path=safe_name,
            size_bytes=len(content),
        )

    _ensure_api_key()
    index_msg = await anyio.to_thread.run_sync(
        lambda: index_document.invoke({"file_path": str(dest)})
    )
    if index_msg.startswith(("Unable to index", "File not found", "No readable content")):
        raise HTTPException(status_code=400, detail=index_msg)

    return UploadResponse(
        filename=safe_name,
        file_path=safe_name,
        size_bytes=len(content),
        indexed=True,
        chunks_added=_parse_chunks_added(index_msg),
        message=index_msg,
    )


@router.post("/index", response_model=IndexResponse)
async def index_existing_file(payload: IndexRequest) -> IndexResponse:
    _ensure_api_key()
    try:
        resolved = resolve_allowed_file(payload.filename)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if resolved.suffix.lower() not in INDEXABLE_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"File type '{resolved.suffix.lower()}' cannot be indexed. Supported: {', '.join(sorted(INDEXABLE_EXTENSIONS))}",
        )

    index_msg = await anyio.to_thread.run_sync(
        lambda: index_document.invoke({"file_path": str(resolved)})
    )
    if index_msg.startswith(("Unable to index", "File not found", "No readable content")):
        raise HTTPException(status_code=400, detail=index_msg)

    return IndexResponse(
        filename=resolved.name,
        chunks_added=_parse_chunks_added(index_msg),
        message=index_msg,
    )


@router.get("/files", response_model=FilesResponse)
async def list_files() -> FilesResponse:
    return FilesResponse(
        outputs=_list_directory(OUTPUT_DIR, "output", include_download_url=True),
        uploads=_list_directory(UPLOADS_DIR, "upload", include_download_url=False),
        samples=_list_directory(SAMPLE_FILES_DIR, "sample", include_download_url=False),
    )


@router.get("/download/{filename}")
async def download_output_file(filename: str) -> FileResponse:
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Invalid filename.")

    safe_name = sanitize_filename(filename, fallback="")
    if not safe_name or safe_name != filename:
        raise HTTPException(status_code=400, detail="Invalid filename.")

    output_root = OUTPUT_DIR.resolve()
    target = (output_root / safe_name).resolve()
    if not target.is_relative_to(output_root):
        raise HTTPException(status_code=400, detail="Invalid file path.")
    if not target.is_file():
        raise HTTPException(status_code=404, detail=f"File not found: {safe_name}")

    return FileResponse(path=target, filename=target.name)
