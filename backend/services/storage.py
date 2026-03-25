import json
import os
import logging
from pathlib import Path
from threading import Lock
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

SUMMARIES_FILE = Path(__file__).parent.parent / "summaries.json"
DOCUMENTS_FILE = Path(__file__).parent.parent / "documents.json"

_file_lock = Lock()


def _load_json(path: Path) -> dict:
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def _save_json(path: Path, data: dict):
    with _file_lock:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)


def store_summary(doc_id: str, summary: str):
    """Store full (untruncated) summary keyed by doc_id."""
    data = _load_json(SUMMARIES_FILE)
    data[doc_id] = summary
    _save_json(SUMMARIES_FILE, data)


def get_summary(doc_id: str) -> str:
    data = _load_json(SUMMARIES_FILE)
    return data.get(doc_id, "")


def delete_summary(doc_id: str):
    data = _load_json(SUMMARIES_FILE)
    data.pop(doc_id, None)
    _save_json(SUMMARIES_FILE, data)


def store_document(
    doc_id: str,
    title: str,
    source_type: str,
    chunk_count: int,
    summary: str = "",
    upload_date: str = "",
):
    """Store document metadata for listing. upload_date should be ISO 8601 (REQ-012)."""
    if not upload_date:
        upload_date = datetime.now(timezone.utc).isoformat()
    data = _load_json(DOCUMENTS_FILE)
    data[doc_id] = {
        "doc_id": doc_id,
        "title": title,
        "source_type": source_type,
        "chunk_count": chunk_count,
        "summary": summary[:500],
        "upload_date": upload_date,
    }
    _save_json(DOCUMENTS_FILE, data)


def list_documents() -> list[dict]:
    data = _load_json(DOCUMENTS_FILE)
    return list(data.values())


def get_document(doc_id: str) -> dict | None:
    data = _load_json(DOCUMENTS_FILE)
    return data.get(doc_id)


def delete_document(doc_id: str):
    data = _load_json(DOCUMENTS_FILE)
    data.pop(doc_id, None)
    _save_json(DOCUMENTS_FILE, data)


def update_document_title(doc_id: str, new_title: str) -> bool:
    data = _load_json(DOCUMENTS_FILE)
    if doc_id in data:
        data[doc_id]["title"] = new_title
        _save_json(DOCUMENTS_FILE, data)
        return True
    return False
