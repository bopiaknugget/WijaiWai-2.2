import tempfile
import os
import logging
from fastapi import APIRouter, HTTPException
from models.schemas import NoteRequest, NoteResponse, SourceType
from services.ingest import run_ingest_pipeline

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["note"])


@router.post("/note", response_model=NoteResponse)
async def create_note(request: NoteRequest):
    """
    Accept raw text, run ingest pipeline synchronously (notes are small).
    Returns doc_id, title, chunk_count.
    """
    # Write text to temp file for consistent pipeline interface
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8") as f:
        f.write(request.text)
        temp_path = f.name

    try:
        result = await run_ingest_pipeline(
            file_path=temp_path,
            filename="note.txt",
            file_size=len(request.text.encode("utf-8")),
            source_type_override=SourceType.note,
        )
        return NoteResponse(
            doc_id=result["doc_id"],
            title=result["title"],
            chunk_count=result["chunk_count"],
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.exception("Note creation failed")
        raise HTTPException(status_code=500, detail=f"เกิดข้อผิดพลาด: {str(e)}")
    finally:
        try:
            os.unlink(temp_path)
        except OSError:
            pass
