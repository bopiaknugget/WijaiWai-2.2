import asyncio
import json
import os
import logging
from uuid import uuid4
from fastapi import APIRouter, UploadFile, File, BackgroundTasks, HTTPException
from fastapi.responses import StreamingResponse
from models.schemas import UploadResponse, JobStatus
from services.ingest import save_upload_to_temp, validate_file, run_ingest_pipeline
from core.config import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["upload"])

# In-memory job store — acceptable for single-user tool (per architecture decision)
job_store: dict[str, dict] = {}


async def _ingest_background(job_id: str, file_path: str, filename: str, file_size: int):
    """Background task that runs the full ingest pipeline and updates job_store."""
    try:
        job_store[job_id] = {"status": "processing", "progress": 10, "message": "กำลังอ่านไฟล์"}

        # Run the pipeline (this calls validate, parse, chunk, summarize, embed, upsert)
        result = await run_ingest_pipeline(file_path, filename, file_size)

        job_store[job_id] = {
            "status": "done",
            "progress": 100,
            "message": "บันทึกเรียบร้อย",
            "title": result["title"],
            "doc_id": result["doc_id"],
        }
    except ValueError as e:
        job_store[job_id] = {"status": "error", "progress": 0, "message": str(e)}
    except Exception as e:
        logger.exception(f"Ingest failed for job {job_id}")
        job_store[job_id] = {"status": "error", "progress": 0, "message": f"เกิดข้อผิดพลาด: {str(e)}"}
    finally:
        # Clean up temp file
        try:
            os.unlink(file_path)
        except OSError:
            pass


@router.post("/upload", response_model=UploadResponse, status_code=202)
async def upload_file(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    """
    Accept a PDF, DOCX, or TXT file. Save to temp, spawn background ingest task.
    Returns job_id immediately (HTTP 202).
    """
    # Read file content and save to temp
    content = await file.read()
    file_size = len(content)

    # Quick size check before saving
    if file_size > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"ไฟล์มีขนาดเกิน {settings.MAX_FILE_SIZE_MB} MB"
        )

    # Determine suffix from filename
    suffix = ""
    if file.filename:
        suffix = os.path.splitext(file.filename)[1]

    temp_path = save_upload_to_temp(content, suffix=suffix)

    job_id = str(uuid4())
    job_store[job_id] = {"status": "pending", "progress": 0, "message": "รอดำเนินการ"}

    background_tasks.add_task(
        _ingest_background, job_id, temp_path, file.filename or "unknown", file_size
    )

    return UploadResponse(job_id=job_id)


@router.get("/upload/progress/{job_id}")
async def upload_progress(job_id: str):
    """
    SSE endpoint streaming upload progress events.
    Events are JSON with: status, progress (0-100), message (Thai), title, doc_id.
    """
    if job_id not in job_store:
        raise HTTPException(status_code=404, detail="Job not found")

    async def event_generator():
        while True:
            state = job_store.get(job_id, {})
            yield f"data: {json.dumps(state, ensure_ascii=False)}\n\n"
            if state.get("status") in ("done", "error"):
                # Clean up job from store after terminal state is sent
                break
            await asyncio.sleep(0.5)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )
