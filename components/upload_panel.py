import streamlit as st
import threading
import asyncio
import tempfile
import os
import time

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SOURCE_TYPE_LABELS = {
    "pdf": "PDF",
    "docx": "DOCX",
    "txt": "TXT",
    "note": "โน้ต",
}

ACCEPTED_TYPES = ["pdf", "docx", "txt"]

# ---------------------------------------------------------------------------
# Thread-safe job store (plain dict — accessible from background threads)
# st.session_state cannot be read/written from non-main threads.
# ---------------------------------------------------------------------------
_job_store: dict = {}
_job_store_lock = threading.Lock()


def _job_get(job_key: str) -> dict | None:
    with _job_store_lock:
        return _job_store.get(job_key)


def _job_set(job_key: str, data: dict):
    with _job_store_lock:
        _job_store[job_key] = data


def _job_update(job_key: str, **kwargs):
    with _job_store_lock:
        if job_key in _job_store:
            _job_store[job_key].update(kwargs)


# ---------------------------------------------------------------------------
# Background worker
# ---------------------------------------------------------------------------

def _ingest_worker(tmp_path: str, filename: str, file_size: int, job_key: str, source_type_override=None):
    """
    Run the async ingest pipeline in a dedicated event loop.
    Writes progress to _job_store (thread-safe plain dict) — NOT st.session_state.
    """
    from services.ingest import run_ingest_pipeline

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    try:
        _job_update(job_key, status="running", progress=0.1, stage="กำลังอ่านไฟล์")

        result = loop.run_until_complete(
            run_ingest_pipeline(tmp_path, filename, file_size, source_type_override)
        )

        _job_update(job_key, status="done", progress=1.0, stage="บันทึกเรียบร้อย", result=result)

    except Exception as e:
        _job_update(job_key, status="error", error=str(e))

    finally:
        loop.close()
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


# ---------------------------------------------------------------------------
# File upload handler
# ---------------------------------------------------------------------------

def _handle_file_upload(uploaded_file):
    """Write uploaded file to temp storage and start background ingest thread."""
    suffix = os.path.splitext(uploaded_file.name)[1] or ".tmp"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(uploaded_file.read())
        tmp_path = tmp.name

    job_key = f"job_{uploaded_file.name}_{int(time.time())}"

    # Initialize job in thread-safe store BEFORE starting thread
    _job_set(job_key, {
        "status": "pending",
        "progress": 0.0,
        "stage": "",
        "result": None,
        "error": None,
    })
    st.session_state.active_job_key = job_key

    thread = threading.Thread(
        target=_ingest_worker,
        args=(tmp_path, uploaded_file.name, uploaded_file.size, job_key),
        daemon=True,
    )
    thread.start()


# ---------------------------------------------------------------------------
# Note handler
# ---------------------------------------------------------------------------

def _handle_note_submit(note_text: str):
    """Write note text to a temp .txt file and start background ingest thread."""
    from models.schemas import SourceType

    file_size = len(note_text.encode("utf-8"))
    filename = "note.txt"

    with tempfile.NamedTemporaryFile(delete=False, suffix=".txt", mode="w", encoding="utf-8") as tmp:
        tmp.write(note_text)
        tmp_path = tmp.name

    job_key = f"job_note_{int(time.time())}"

    _job_set(job_key, {
        "status": "pending",
        "progress": 0.0,
        "stage": "",
        "result": None,
        "error": None,
    })
    st.session_state.active_job_key = job_key

    thread = threading.Thread(
        target=_ingest_worker,
        args=(tmp_path, filename, file_size, job_key, SourceType.note),
        daemon=True,
    )
    thread.start()


# ---------------------------------------------------------------------------
# Progress display
# ---------------------------------------------------------------------------

def _render_progress():
    """Poll active job from _job_store and show progress bar. Auto-reruns until done."""
    job_key = st.session_state.get("active_job_key")
    if not job_key:
        return

    job = _job_get(job_key)
    if not job:
        return

    status = job.get("status")

    if status in ("pending", "running"):
        st.progress(job["progress"], text=job["stage"] or "กำลังประมวลผล...")
        time.sleep(0.3)
        st.rerun()

    elif status == "done":
        st.success("อัปโหลดสำเร็จ!")
        st.session_state.upload_result = job["result"]
        # Refresh doc list immediately
        from services.storage import list_documents
        st.session_state.doc_list = list_documents()
        del st.session_state["active_job_key"]
        st.rerun()

    elif status == "error":
        st.error(f"เกิดข้อผิดพลาด: {job.get('error', 'ไม่ทราบสาเหตุ')}")
        if "active_job_key" in st.session_state:
            del st.session_state["active_job_key"]


# ---------------------------------------------------------------------------
# Title edit after successful upload
# ---------------------------------------------------------------------------

def _render_title_edit():
    """Show editable title field after a successful upload."""
    result = st.session_state.get("upload_result")
    if not result:
        return

    from services.storage import update_document_title, list_documents

    st.markdown("**ชื่อเอกสารที่สร้างโดย AI:**")
    new_title = st.text_input("ชื่อเอกสาร", value=result["title"], key="title_edit")

    if st.button("บันทึกชื่อ"):
        update_document_title(result["doc_id"], new_title)
        st.session_state.doc_list = list_documents()
        del st.session_state["upload_result"]
        st.rerun()


# ---------------------------------------------------------------------------
# Document list
# ---------------------------------------------------------------------------

def _render_doc_list():
    """Display stored documents with source_type badge and delete button."""
    docs = st.session_state.get("doc_list", [])

    if not docs:
        st.caption("ยังไม่มีเอกสาร")
        return

    for doc in docs:
        col_info, col_del = st.columns([4, 1])
        with col_info:
            badge = SOURCE_TYPE_LABELS.get(doc.get("source_type", ""), "?")
            st.markdown(f"**{doc['title']}** `{badge}`")
        with col_del:
            if st.button("ลบ", key=f"del_{doc['doc_id']}"):
                _delete_document(doc["doc_id"])
                st.rerun()


# ---------------------------------------------------------------------------
# Delete document
# ---------------------------------------------------------------------------

def _delete_document(doc_id: str):
    """Remove document vectors from Pinecone and metadata from storage."""
    from core.pinecone_client import get_index
    from services.storage import delete_document, delete_summary, list_documents

    # Remove vectors from Pinecone — degrade gracefully on failure
    try:
        idx = get_index()
        idx.delete(filter={"doc_id": {"$eq": doc_id}})
    except Exception:
        pass  # Local cleanup proceeds even if Pinecone deletion fails

    delete_document(doc_id)
    delete_summary(doc_id)
    st.session_state.doc_list = list_documents()


# ---------------------------------------------------------------------------
# Main render function
# ---------------------------------------------------------------------------

def render_upload_panel():
    """Render the left-column upload panel with all interactive sections."""
    st.markdown('<p style="font-size:1.33rem;font-weight:700;font-family:Prompt,Montserrat,sans-serif;margin-bottom:0.3rem;">อัปโหลดเอกสาร</p>', unsafe_allow_html=True)

    uploaded_file = st.file_uploader(
        "เลือกไฟล์",
        type=ACCEPTED_TYPES,
        key="file_uploader",
    )

    # Only start a new upload job if no job is already active AND this specific
    # file has not been processed yet.  Without the file-ID guard, deleting
    # active_job_key on completion causes a new job to fire on every rerun
    # while the file widget still holds the same file (infinite restart loop).
    if uploaded_file is not None:
        file_id = f"{uploaded_file.name}_{uploaded_file.size}"
        if (not st.session_state.get("active_job_key")
                and st.session_state.get("_processed_file_id") != file_id):
            st.session_state["_processed_file_id"] = file_id
            _handle_file_upload(uploaded_file)
    else:
        # File cleared by user — reset so the same file can be re-uploaded later
        st.session_state.pop("_processed_file_id", None)

    _render_progress()
    _render_title_edit()

    st.divider()

    # Paste-as-note section
    st.markdown('<p style="font-size:1rem;font-weight:700;font-family:Prompt,Montserrat,sans-serif;margin-bottom:0.3rem;">วางข้อความเป็นโน้ต</p>', unsafe_allow_html=True)
    note_text = st.text_area("วางข้อความที่นี่", key="note_input", height=150)
    if st.button("บันทึกโน้ต") and note_text.strip():
        _handle_note_submit(note_text)
        st.rerun()

    st.divider()

    st.markdown('<p style="font-size:1rem;font-weight:700;font-family:Prompt,Montserrat,sans-serif;margin-bottom:0.3rem;">เอกสารทั้งหมด</p>', unsafe_allow_html=True)
    _render_doc_list()
