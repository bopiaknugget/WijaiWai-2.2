---
phase: 01-backend-foundation
plan: 02
subsystem: api
tags: [pdfminer, python-docx, python-magic, pinecone, tenacity, httpx, thai-chunking, rag-ingest]

# Dependency graph
requires:
  - phase: 01-backend-foundation/01-01
    provides: "FastAPI app, Pinecone client singleton (get_index), pydantic-settings config (Settings), Pydantic schema surface (SourceType, VectorMetadata, DocumentInfo)"
provides:
  - "File parsing: PDF (pdfminer.six page-by-page), DOCX (python-docx), TXT (UTF-8)"
  - "File validation: 20 MB size gate, python-magic MIME type check"
  - "Thai-aware character chunking: ~1000 chars / 150-char overlap, Thai separator priority list"
  - "Pinecone batch upsert via upsert_records(), batches of 96, tenacity retry on failure"
  - "Summary truncated to 500 chars in Pinecone metadata; 38KB pre-upsert assertion"
  - "OpenThaiGPT title+summary generation via httpx.AsyncClient (no openai SDK)"
  - "summaries.json persistence (full text, keyed by doc_id)"
  - "documents.json persistence (metadata: title, source_type, chunk_count, summary, upload_date)"
  - "Full ingest pipeline orchestrator: run_ingest_pipeline() wires all steps end-to-end"
affects: [routers, documents-api, delete-api, chat-retrieval]

# Tech tracking
tech-stack:
  added:
    - pdfminer.six (PDF page-by-page extraction)
    - python-docx (DOCX paragraph iteration)
    - python-magic + python-magic-bin (server-side MIME type detection)
    - tenacity (exponential backoff retry for Pinecone upserts)
    - httpx.AsyncClient (OpenThaiGPT HTTP calls)
  patterns:
    - "Write upload to tempfile first, open by path — never BytesIO for PDF (OOM safety)"
    - "Batch upsert 96 records per call with @retry decorator (tenacity)"
    - "Separate storage for full summary (summaries.json) vs truncated metadata in Pinecone"
    - "store_document() called in run_ingest_pipeline() to populate documents.json for GET/DELETE endpoints"
    - "Thread-safe JSON writes via threading.Lock in storage.py"

key-files:
  created:
    - backend/services/ingest.py
    - backend/services/summary.py
    - backend/services/storage.py
  modified: []

key-decisions:
  - "python-magic-bin installed (Windows libmagic DLL bundled) — not just python-magic which requires separate libmagic install"
  - "Thai separators priority: \\n\\n > \\n > ๚ > ๛ > । > 。> space > char-level fallback — avoids mid-word cuts"
  - "Metadata size asserted < 38KB (not 40KB) as safety margin against Pinecone 40KB limit"
  - "summary[:500] truncation applied both in Pinecone records and documents.json to stay within limits"
  - "store_document() called with datetime.now(timezone.utc).isoformat() for REQ-012 upload_date"

patterns-established:
  - "Ingest pipeline pattern: validate -> extract -> chunk -> uuid4() -> generate_title_and_summary -> embed_and_upsert -> store_summary -> store_document"
  - "All JSON file I/O gated by threading.Lock to prevent concurrent write corruption"
  - "httpx.AsyncClient (not requests, not openai SDK) for all external API calls per project constraint"

requirements-completed: [REQ-003, REQ-004, REQ-005, REQ-006, REQ-007, REQ-015, REQ-016, REQ-039]

# Metrics
duration: 11min
completed: 2026-03-24
---

# Phase 01 Plan 02: Ingest Pipeline Services Summary

**PDF/DOCX/TXT parsing with OOM-safe pdfminer.six, Thai character chunking (1000 chars/150 overlap), Pinecone batch upsert (96/batch) with tenacity retry, OpenThaiGPT httpx title+summary, and JSON file storage for summaries and document metadata**

## Performance

- **Duration:** 11 min
- **Started:** 2026-03-23T21:30:30Z
- **Completed:** 2026-03-23T21:41:46Z
- **Tasks:** 3
- **Files modified:** 3

## Accomplishments

- File parsing pipeline: PDF via pdfminer.six page-by-page generator (OOM-safe), DOCX via python-docx paragraph iteration, TXT via UTF-8 pathlib read
- File validation: 20 MB size limit + python-magic server-side MIME check (rejects exe/zip disguised as PDF)
- Thai-aware chunking: character-count splitting with Thai separator priority list, ~1000 chars, 150-char overlap
- Pinecone batch upsert: records batched at 96, tenacity @retry with exponential backoff (1s/2s/4s, 3 attempts), 38KB pre-upsert assertion
- OpenThaiGPT integration: httpx.AsyncClient POST to /v1/chat/completions, TITLE:/SUMMARY: parsing with fallback
- JSON storage: summaries.json (full text) + documents.json (metadata with upload_date) for list/delete API support

## Task Commits

Each task was committed atomically:

1. **Task 1: File parsing and validation services** - `ebf32c3` (feat) — also includes Task 2 content (ingest.py written atomically)
2. **Task 2: Embedding, upsert, and batch retry logic** - included in `ebf32c3` (embed_and_upsert, run_ingest_pipeline in same file)
3. **Task 3: Summary service and storage service** - `2e46c88` (feat)

**Plan metadata:** (see final commit below)

## Files Created/Modified

- `backend/services/ingest.py` - File parsing, validation, Thai chunking, Pinecone batch upsert with retry, full pipeline orchestrator
- `backend/services/summary.py` - OpenThaiGPT title+summary via httpx.AsyncClient, TITLE:/SUMMARY: parsing
- `backend/services/storage.py` - Thread-safe JSON persistence: summaries.json (full summary) + documents.json (metadata, upload_date, CRUD)

## Decisions Made

- `python-magic-bin` installed on Windows for bundled libmagic DLL — without it, `import magic` fails on Windows even with python-magic installed
- Thai separator list ends with `""` (empty string) as char-level fallback ensuring chunking always produces output regardless of text content
- Pre-upsert assertion uses 38KB (not 40KB) as a conservative safety margin against Pinecone's 40KB per-vector metadata limit
- `run_ingest_pipeline()` is async because it `await`s `generate_title_and_summary()` — consistent with FastAPI's async request handling

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Installed python-magic-bin for Windows libmagic support**
- **Found during:** Task 1 (file validation)
- **Issue:** `import magic` failed with `ModuleNotFoundError: No module named 'magic'` — python-magic package listed in requirements.txt but the Windows DLL wrapper (python-magic-bin) was not installed
- **Fix:** Ran `pip install python-magic-bin` (bundles libmagic.dll for Windows)
- **Files modified:** None (environment fix only)
- **Verification:** `import magic` succeeds; syntax check passes
- **Committed in:** N/A (pip install, not a code change)

---

**Total deviations:** 1 auto-fixed (Rule 3 - blocking environment dependency)
**Impact on plan:** Minor environment fix. All planned code written exactly as specified.

## Issues Encountered

- Background bash tasks (run_in_background) produced no output in this environment — used Windows Python path (`/c/Users/USER/AppData/Local/Python/pythoncore-3.14-64/python.exe`) and `-m py_compile` for syntax verification instead. All acceptance criteria verified via AST parsing and grep.
- `python -c` via git bash segfaults intermittently — used `-m py_compile` for reliable syntax checking.

## User Setup Required

None - no external service configuration required for these services. API keys already configured in .env from Plan 01-01.

## Next Phase Readiness

- `run_ingest_pipeline()` is ready to be called from FastAPI router endpoints (Plan 01-03)
- `list_documents()`, `get_document()`, `delete_document()`, `update_document_title()` ready for document management API endpoints
- `store_summary()` / `get_summary()` ready for summary retrieval endpoints
- No blockers — all three service modules pass syntax check and acceptance criteria

---
*Phase: 01-backend-foundation*
*Completed: 2026-03-24*

## Self-Check: PASSED

- FOUND: backend/services/ingest.py
- FOUND: backend/services/summary.py
- FOUND: backend/services/storage.py
- FOUND: .planning/phases/01-backend-foundation/01-02-SUMMARY.md
- FOUND commit: ebf32c3 (feat(01-02): implement file parsing and validation services)
- FOUND commit: 2e46c88 (feat(01-02): add summary and storage services)
