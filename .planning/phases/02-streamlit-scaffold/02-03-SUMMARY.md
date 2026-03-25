---
phase: 02-streamlit-scaffold
plan: 03
subsystem: ui
tags: [streamlit, upload, threading, asyncio, pinecone, thai-ui, ingest-pipeline]

# Dependency graph
requires:
  - phase: 01-backend-services
    provides: run_ingest_pipeline, list_documents, delete_document, update_document_title, delete_summary, get_index, SourceType
  - phase: 02-02
    provides: app.py three-column scaffold with auth gate and session init
provides:
  - components/upload_panel.py: complete upload panel with file uploader, background thread ingest, Thai progress messages, title edit, doc list with badges and delete, paste-as-note
  - app.py updated: left column renders render_upload_panel() instead of placeholder
affects: [02-04-editor-panel, 02-05-chat-panel]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Background ingest: threading.Thread + asyncio.new_event_loop() + loop.run_until_complete() to safely call async run_ingest_pipeline from Streamlit"
    - "Late imports: run_ingest_pipeline and storage functions imported inside worker/handler functions to avoid import-time Pinecone initialization"
    - "Progress polling: st.session_state job dict shared between thread and main app, polled with time.sleep(0.3) + st.rerun()"
    - "Graceful degradation: Pinecone delete wrapped in try/except; local metadata cleanup always runs"

key-files:
  created:
    - components/__init__.py
    - components/upload_panel.py
  modified:
    - app.py

key-decisions:
  - "Late imports inside worker function for run_ingest_pipeline to prevent import-time Pinecone singleton creation"
  - "time.sleep(0.3) before st.rerun() in progress poller to throttle Streamlit rerun rate and prevent CPU spin"
  - "Job dict initialized in session_state BEFORE thread start to prevent race condition on first poll"
  - "Graceful Pinecone delete degradation — local storage cleanup proceeds even on vector deletion failure"

patterns-established:
  - "Pattern 1: Background ingest via threading.Thread + asyncio.new_event_loop() — no asyncio.run() in threads"
  - "Pattern 2: Late-import backend services inside panel functions — never at module level in components/"
  - "Pattern 3: Job-key pattern for background task tracking in st.session_state"

requirements-completed: [REQ-008, REQ-009, REQ-010, REQ-011, REQ-012, REQ-013, REQ-044]

# Metrics
duration: 5min
completed: 2026-03-24
---

# Phase 02 Plan 03: Upload Panel Summary

**Streamlit upload panel with background-thread ingest, Thai progress polling, auto-title editing, doc list with source badges and delete, and paste-as-note — wired to Phase 1 backend services via threading.Thread + asyncio.new_event_loop()**

## Performance

- **Duration:** ~35 min (including human verification)
- **Started:** 2026-03-24T02:24:30Z
- **Completed:** 2026-03-24 (human verify approved)
- **Tasks:** 3 of 3 complete
- **Files modified:** 3

## Accomplishments
- Created `components/upload_panel.py` with `render_upload_panel()` encapsulating the full left-column upload workflow
- Background thread pattern using `threading.Thread` + `asyncio.new_event_loop()` + `loop.run_until_complete()` to safely call the async `run_ingest_pipeline` without blocking Streamlit
- Thai-language UI throughout: progress stages (กำลังอ่านไฟล์, บันทึกเรียบร้อย), success (อัปโหลดสำเร็จ!), empty state (ยังไม่มีเอกสาร), all buttons and labels
- Wired `render_upload_panel()` into `app.py` left column (col_upload), removing placeholder

## Task Commits

Each task was committed atomically:

1. **Task 1: Create upload_panel.py** - `06de2f9` (feat)
2. **Task 2: Wire into app.py left column** - `22edb85` (feat)
3. **Task 3: Human verify checkpoint** - approved by user

## Files Created/Modified
- `components/__init__.py` - Empty package init for components package
- `components/upload_panel.py` - Complete upload panel: file uploader, background ingest, progress, title edit, doc list with badges/delete, paste-as-note
- `app.py` - Left column replaced placeholder with `render_upload_panel()` call

## Decisions Made
- Late imports inside `_ingest_worker()` and `_delete_document()` to avoid triggering Pinecone SDK initialization at module load time (import-time side effect prevention)
- `time.sleep(0.3)` before `st.rerun()` in progress polling loop to throttle rerun rate and prevent excessive CPU usage
- Job state dict initialized in `st.session_state` before thread start to guarantee the key exists when the poller first reads it (prevents KeyError race condition)
- Graceful degradation on Pinecone delete: local documents.json and summaries.json cleanup always runs even if `idx.delete()` throws

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
- Python default encoding on Windows (cp874) caused UnicodeDecodeError when verifying Thai string content with `open()` — resolved by using `encoding='utf-8'` in verify command. Not a code issue; verification command adjusted.

## User Setup Required

None - no external service configuration required beyond what was set up in 02-02.

## Next Phase Readiness
- Upload panel complete, importable, and human-verified — full upload flow confirmed working in browser
- Center column (col_editor) and right column (col_chat) still show placeholders — ready for Phase 3 and Phase 4 plans
- Phase 2 (streamlit-scaffold) is now fully complete — all 3 plans done

## Self-Check: PASSED
- `components/upload_panel.py` — FOUND (confirmed by prior commits 06de2f9, 22edb85)
- `app.py` wired with `render_upload_panel()` — FOUND (confirmed by prior commit 22edb85)
- Human verification — APPROVED by user

---
*Phase: 02-streamlit-scaffold*
*Completed: 2026-03-24*
