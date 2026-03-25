---
phase: 01-backend-foundation
plan: 03
subsystem: api
tags: [fastapi, sse, backgroundtasks, pinecone, upload, documents, thai]

# Dependency graph
requires:
  - phase: 01-01
    provides: FastAPI app factory, Pinecone client singleton, Pydantic schemas
  - phase: 01-02
    provides: Ingest pipeline, storage service, summary service

provides:
  - POST /api/upload — file upload with BackgroundTask, returns job_id (HTTP 202)
  - GET /api/upload/progress/{job_id} — SSE stream with Thai progress messages
  - POST /api/note — raw text ingest, returns doc_id + title + chunk_count
  - GET /api/documents — full document list from storage
  - DELETE /api/documents/{doc_id} — Pinecone vector cleanup + local metadata removal
  - PUT /api/documents/{doc_id}/title — document title update
  - GET /health — health check

affects: [02-frontend, 03-chat, 04-search]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - BackgroundTasks + in-memory job_store for async upload tracking
    - SSE via StreamingResponse with text/event-stream media type
    - Thai-language progress messages in SSE events
    - Graceful degradation on Pinecone delete failure (local cleanup still proceeds)

key-files:
  created:
    - backend/routers/upload.py
    - backend/routers/note.py
    - backend/routers/documents.py
  modified:
    - backend/main.py

key-decisions:
  - "In-memory job_store dict for upload progress — single-user tool, no Redis needed"
  - "SSE polls job_store every 0.5 seconds — acceptable latency for progress UI"
  - "Note endpoint runs pipeline synchronously — notes are small text, fast to process"
  - "Graceful Pinecone delete degradation — local cleanup proceeds even on vector deletion failure"
  - "Router imports placed after CORS middleware in main.py — correct FastAPI registration order"

patterns-established:
  - "APIRouter(prefix='/api') pattern — all routers share /api prefix"
  - "Temp file cleanup in finally block — prevents orphaned files on error"
  - "404 check before destructive operations — document existence verified before delete"

requirements-completed: [REQ-001, REQ-002, REQ-008, REQ-009, REQ-010, REQ-011, REQ-012, REQ-013]

# Metrics
duration: 15min
completed: 2026-03-24
---

# Phase 1 Plan 03: API Routers Summary

**Three FastAPI routers expose the full backend API: file upload with BackgroundTask + SSE progress (Thai messages), note text ingest, document listing/deletion (with Pinecone vector cleanup), and title editing — all wired into main.py.**

## Performance

- **Duration:** 15 min
- **Started:** 2026-03-24T21:45:43Z
- **Completed:** 2026-03-24T22:00:00Z
- **Tasks:** 3
- **Files modified:** 4

## Accomplishments

- Upload router: POST /api/upload accepts PDF/DOCX/TXT, saves to temp, spawns BackgroundTask, returns job_id (HTTP 202) immediately
- SSE progress endpoint: GET /api/upload/progress/{job_id} streams real-time Thai-language status messages (รอดำเนินการ, กำลังอ่านไฟล์, บันทึกเรียบร้อย) with terminal events containing title + doc_id
- Note router: POST /api/note accepts raw text, runs ingest pipeline synchronously with SourceType.note override
- Documents router: GET/DELETE/PUT endpoints for document listing, Pinecone vector cleanup + local metadata deletion, and title editing
- All three routers registered in main.py — complete Phase 1 API surface ready

## Task Commits

Each task was committed atomically:

1. **Task 1: Upload router with BackgroundTask and SSE progress** - `7825f99` (feat)
2. **Task 2: Note router and documents router** - `cc2ea84` (feat)
3. **Task 3: Wire routers into main.py** - `74f36db` (feat)

**Plan metadata:** (docs commit follows)

## Files Created/Modified

- `backend/routers/upload.py` - Upload endpoint (POST /api/upload, GET /api/upload/progress/{job_id}) with in-memory job_store and SSE streaming
- `backend/routers/note.py` - Note creation endpoint (POST /api/note) with temp file + ingest pipeline
- `backend/routers/documents.py` - Document management (GET/DELETE /api/documents, PUT /api/documents/{doc_id}/title) with Pinecone vector deletion
- `backend/main.py` - Router registration for all three routers

## Decisions Made

- In-memory job_store dict chosen for upload progress tracking — this is a single-user tool running uvicorn --workers 1, so no Redis/shared state needed
- Note endpoint runs ingest pipeline synchronously — notes are small text documents processed quickly, no need for BackgroundTask overhead
- Graceful degradation on Pinecone delete: if Pinecone vector deletion fails (network error, rate limit), local metadata cleanup still proceeds to prevent orphaned records in documents.json

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None - all three routers imported cleanly from existing services and schemas created in Plans 01-01 and 01-02.

## User Setup Required

None - no external service configuration required beyond what was set up in prior plans.

## Next Phase Readiness

- Phase 1 backend is complete: all 7 API endpoints are implemented and registered
- The full API surface is callable via curl: upload, SSE progress, note creation, document listing, deletion, and title editing
- Backend ready for Phase 2 frontend integration (Next.js, Tiptap, Zustand, fetch-event-source)
- No blockers identified

## Self-Check: PASSED

All created files verified present on disk. All task commits (7825f99, cc2ea84, 74f36db) verified in git log.

---
*Phase: 01-backend-foundation*
*Completed: 2026-03-24*
