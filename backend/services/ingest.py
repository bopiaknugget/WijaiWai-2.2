import tempfile
import os
import json
from pathlib import Path
from uuid import uuid4
from datetime import datetime, timezone

import magic
from pdfminer.high_level import extract_pages
from pdfminer.layout import LTTextContainer
from docx import Document
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from core.config import settings
from models.schemas import SourceType, VectorMetadata


# ---------------------------------------------------------------------------
# File validation
# ---------------------------------------------------------------------------

def validate_file(file_path: str, file_size: int, filename: str) -> SourceType:
    """
    Validate uploaded file: enforce size limit and MIME type check.
    Returns SourceType if valid, raises ValueError otherwise.
    """
    max_bytes = settings.MAX_FILE_SIZE_MB * 1024 * 1024
    if file_size > max_bytes:
        raise ValueError(f"File exceeds {settings.MAX_FILE_SIZE_MB} MB limit")

    mime = magic.from_file(file_path, mime=True)

    mime_to_source = {
        "application/pdf": SourceType.pdf,
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document": SourceType.docx,
        "text/plain": SourceType.txt,
    }

    if mime not in mime_to_source:
        raise ValueError(
            f"Unsupported file type: {mime}. Only PDF, DOCX, and TXT files are accepted."
        )

    return mime_to_source[mime]


# ---------------------------------------------------------------------------
# Text extraction
# ---------------------------------------------------------------------------

def extract_text_pdf(file_path: str) -> str:
    """
    Extract text from PDF page-by-page using pdfminer.six generator.
    NEVER loads the full file into memory — each LTPage is yielded individually.
    """
    pages_text = []
    for page_layout in extract_pages(file_path):
        page_text = ""
        for element in page_layout:
            if isinstance(element, LTTextContainer):
                page_text += element.get_text()
        pages_text.append(page_text)
    return "\n".join(pages_text)


def extract_text_docx(file_path: str) -> str:
    """Extract text from DOCX via python-docx paragraph iteration."""
    doc = Document(file_path)
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip())


def extract_text_txt(file_path: str) -> str:
    """Read TXT file as UTF-8 text."""
    return Path(file_path).read_text(encoding="utf-8")


def extract_text(file_path: str, source_type: SourceType) -> str:
    """Dispatch to the correct parser based on source_type."""
    if source_type == SourceType.pdf:
        return extract_text_pdf(file_path)
    elif source_type == SourceType.docx:
        return extract_text_docx(file_path)
    elif source_type in (SourceType.txt, SourceType.note):
        return extract_text_txt(file_path)
    else:
        raise ValueError(f"Unsupported source type for text extraction: {source_type}")


# ---------------------------------------------------------------------------
# Thai-aware chunking
# ---------------------------------------------------------------------------

def chunk_thai_text(
    text: str,
    chunk_size: int = None,
    overlap: int = None,
) -> list[str]:
    """
    Split text into chunks of approximately chunk_size characters with overlap.
    Uses Thai-aware separators to avoid splitting mid-sentence.
    """
    if chunk_size is None:
        chunk_size = settings.CHUNK_SIZE
    if overlap is None:
        overlap = settings.CHUNK_OVERLAP

    # Thai-aware separators in priority order
    separators = ["\n\n", "\n", "๚", "๛", "।", "。", " ", ""]

    # Find the highest-priority separator that actually produces segments
    segments = None
    for sep in separators:
        if sep == "":
            # Final fallback: character-level splitting
            segments = list(text)
            break
        parts = text.split(sep)
        if len(parts) > 1:
            # Reattach separator to end of each segment (except last) to preserve boundaries
            segments = []
            for i, part in enumerate(parts):
                if i < len(parts) - 1:
                    segments.append(part + sep)
                else:
                    segments.append(part)
            break

    if segments is None:
        segments = [text]

    # Accumulate segments into chunks
    chunks = []
    current_chunk = ""

    for segment in segments:
        # If adding this segment would exceed chunk_size and we have content, flush
        if current_chunk and len(current_chunk) + len(segment) > chunk_size:
            chunks.append(current_chunk)
            # Start new chunk with overlap from end of previous chunk
            overlap_text = current_chunk[-overlap:] if len(current_chunk) > overlap else current_chunk
            current_chunk = overlap_text + segment
        else:
            current_chunk += segment

        # If a single segment itself exceeds chunk_size, force split with overlap
        while len(current_chunk) > chunk_size + overlap:
            chunks.append(current_chunk[:chunk_size])
            current_chunk = current_chunk[chunk_size - overlap:]

    if current_chunk.strip():
        chunks.append(current_chunk)

    return chunks


# ---------------------------------------------------------------------------
# Temp file helper
# ---------------------------------------------------------------------------

def save_upload_to_temp(file_content: bytes, suffix: str) -> str:
    """
    Write bytes to a temporary file. Returns the file path.
    Caller is responsible for cleanup via os.unlink().
    """
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(file_content)
        return tmp.name


# ---------------------------------------------------------------------------
# Embedding, upsert, and batch retry
# ---------------------------------------------------------------------------

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=8),
    retry=retry_if_exception_type(Exception),
    reraise=True,
)
def _upsert_batch(index, records):
    """Upsert a batch of records to Pinecone with tenacity retry on failure."""
    index.upsert_records(namespace="default", records=records)


def embed_and_upsert(
    chunks: list[str],
    doc_id: str,
    title: str,
    summary: str,
    source_type: SourceType,
) -> int:
    """
    Embed chunks via Pinecone Inference API and upsert in batches of 96.
    Returns total number of chunks upserted.
    """
    from core.pinecone_client import get_index

    index = get_index()

    # Truncate summary to 500 chars for Pinecone metadata limit compliance
    summary_short = summary[:500] if len(summary) > 500 else summary

    records = []
    for i, chunk in enumerate(chunks):
        record = {
            "_id": f"{doc_id}_{i}",
            "text": chunk,  # field_map: {"text": "text"} wires this to embedding
            "doc_id": doc_id,
            "title": title,
            "summary": summary_short,
            "source_type": source_type.value,
            "chunk_index": i,
            "chunk_total": len(chunks),
        }
        # Assert metadata is within Pinecone 40KB limit (guard against summary edge cases)
        assert len(json.dumps(record).encode("utf-8")) < 38000, (
            f"Record {doc_id}_{i} metadata exceeds 38KB safety limit"
        )
        records.append(record)

    # Upsert in batches of 96
    batch_size = 96
    total_upserted = 0
    for batch_start in range(0, len(records), batch_size):
        batch = records[batch_start : batch_start + batch_size]
        _upsert_batch(index, batch)
        total_upserted += len(batch)

    return total_upserted


# ---------------------------------------------------------------------------
# Full ingest pipeline orchestrator
# ---------------------------------------------------------------------------

async def run_ingest_pipeline(
    file_path: str,
    filename: str,
    file_size: int,
    source_type_override: SourceType | None = None,
) -> dict:
    """
    Orchestrate the full ingest pipeline:
    validate -> extract -> chunk -> embed+upsert -> summarize -> store.

    Returns dict with doc_id, title, chunk_count, summary.
    """
    from services.storage import store_summary, store_document
    from services.summary import generate_title_and_summary

    # 1. Validate and determine source type
    if source_type_override is not None:
        source_type = source_type_override
    else:
        source_type = validate_file(file_path, file_size, filename)

    # 2. Extract text
    text = extract_text(file_path, source_type)

    # 3. Chunk text
    chunks = chunk_thai_text(text)

    # 4. Generate unique document ID
    doc_id = str(uuid4())

    # 5. Generate title + summary via OpenThaiGPT
    result = await generate_title_and_summary(text)
    title = result["title"]
    summary = result["summary"]

    # 6. Embed and upsert to Pinecone
    chunk_count = embed_and_upsert(chunks, doc_id, title, summary, source_type)

    # 7. Persist full summary to summaries.json
    store_summary(doc_id, summary)

    # 8. Persist document metadata to documents.json (critical for GET /api/documents and DELETE)
    store_document(
        doc_id,
        title,
        source_type.value,
        chunk_count,
        summary[:500],
        datetime.now(timezone.utc).isoformat(),
    )

    return {
        "doc_id": doc_id,
        "title": title,
        "chunk_count": chunk_count,
        "summary": summary,
    }
