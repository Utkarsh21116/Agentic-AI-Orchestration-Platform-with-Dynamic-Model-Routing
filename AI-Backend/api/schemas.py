from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, description="User prompt or task")
    thread_id: str | None = Field(default=None, description="Conversation thread ID")
    file_path: str = Field(default="", description="Optional uploaded or sample filename")


class CreatedFile(BaseModel):
    filename: str
    download_url: str
    size_bytes: int


class ChatResponse(BaseModel):
    thread_id: str
    response: str
    analysis: dict[str, Any]
    model_role: str
    model_name: str
    verified: bool
    verification_reason: str
    verification_attempts: int
    tools_used: list[str]
    created_files: list[CreatedFile]


class UploadResponse(BaseModel):
    filename: str
    file_path: str
    size_bytes: int
    indexed: bool = False
    chunks_added: int = 0
    message: str = "File uploaded successfully."


class IndexRequest(BaseModel):
    filename: str = Field(..., min_length=1, description="Uploaded or sample filename to index")


class IndexResponse(BaseModel):
    filename: str
    chunks_added: int
    message: str


class FileEntry(BaseModel):
    name: str
    category: Literal["output", "upload", "sample"]
    size_bytes: int
    download_url: str | None = None


class FilesResponse(BaseModel):
    outputs: list[FileEntry]
    uploads: list[FileEntry]
    samples: list[FileEntry]


class HealthResponse(BaseModel):
    status: str
    api_key_configured: bool
    models: dict[str, str]
