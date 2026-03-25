from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum


class SourceType(str, Enum):
    pdf = "pdf"
    docx = "docx"
    txt = "txt"
    note = "note"


class VectorMetadata(BaseModel):
    doc_id: str
    title: str
    summary: str = ""  # Truncated to <=500 chars for Pinecone
    source_type: SourceType
    chunk_index: int
    chunk_total: int
    text: str


class UploadResponse(BaseModel):
    job_id: str


class NoteRequest(BaseModel):
    text: str = Field(..., min_length=1)


class NoteResponse(BaseModel):
    doc_id: str
    title: str
    chunk_count: int


class DocumentInfo(BaseModel):
    doc_id: str
    title: str
    source_type: SourceType
    chunk_count: int
    summary: str = ""
    upload_date: str = ""  # ISO 8601 timestamp, e.g. "2026-03-24T12:00:00" (REQ-012: sidebar shows upload date)


class DocumentListResponse(BaseModel):
    documents: list[DocumentInfo]


class DeleteResponse(BaseModel):
    deleted: bool
    doc_id: str


class JobStatus(BaseModel):
    status: str  # "pending" | "processing" | "done" | "error"
    progress: int = 0  # 0-100
    message: str = ""
    title: Optional[str] = None
    doc_id: Optional[str] = None


class TitleUpdateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
