---
phase: 10-auto-citation
plan: 01
subsystem: ui
tags: [streamlit, apa7, citation, rag, editor, thai]

# Dependency graph
requires:
  - phase: 04-editor-workspace
    provides: _editor_pending staging-key pattern, render_editor_panel, right-click bubble component
  - phase: 03-rag-chat-pipeline
    provides: stream_answer() 3-tuple API
  - phase: 01-backend-services
    provides: storage.list_documents, doc_list session state
  - phase: 02-streamlit-scaffold
    provides: upload panel populating doc_list
provides:
  - Auto-citation button (อ้างอิงอัตโนมัติ) in editor panel
  - APA7 in-text citation prompt template with doc-list grounding
  - Citation approval panel with preview + confirm/cancel flow
  - _build_doc_context() helper for prompt assembly
  - citation_ai_result session state key for pending approval
affects: [future-phases]

# Tech tracking
tech-stack:
  added: []
  patterns: [staging-key confirm/cancel flow, late-import stream_answer inside button handler, content truncation guard for token limits]

key-files:
  created: []
  modified:
    - components/editor_panel.py

key-decisions:
  - "citation_ai_result stores cited_text + original_content + doc_count for approval panel rendering"
  - "Content truncated to MAX_CONTENT_CHARS=3000 before sending to AI to avoid token limit issues"
  - "_build_doc_context uses session-state doc_list (no storage import at module level) — consistent with late-import pattern"
  - "Approval panel uses _editor_pending staging-key (same pattern as custom instruction and template result) to avoid StreamlitAPIException"
  - "Citation button placed below expert review button, both using st.divider() as visual separators"

patterns-established:
  - "Approval-before-apply pattern: AI result stored in session state, shown in panel, user confirms before editor_content is modified"

requirements-completed: []

# Metrics
duration: 8min
completed: 2026-03-25
---

# Phase 10 Plan 01: Auto Citation APA7 Summary

**APA7 auto-citation feature with doc-grounded prompt, 3000-char truncation guard, streaming preview, and confirm/cancel approval panel inserted via _editor_pending staging key**

## Performance

- **Duration:** 8 min
- **Started:** 2026-03-25T05:59:41Z
- **Completed:** 2026-03-25T06:07:00Z
- **Tasks:** 6
- **Files modified:** 1

## Accomplishments

- CITATION_PROMPT_TEMPLATE with APA7 rules — instructs AI to use only documents from the provided list, preventing hallucinated citations
- _build_doc_context() helper builds numbered doc list with title/source_type/summary[:200] to keep prompt size manageable
- "อ้างอิงอัตโนมัติ" button centered below expert review, guarded against empty editor and empty doc_list
- Content truncation to 3000 chars with user-visible caption warning before AI call
- Approval panel with st.info() explaining replacement semantics, original content preview expander, bordered result preview
- Confirm uses _editor_pending + write_epoch + _inhibit_sync staging pattern — no StreamlitAPIException

## Task Commits

Tasks 1-6 were implemented as one atomic commit (all are a single coherent feature addition to one file):

1. **Tasks 1-6: Auto-citation button, doc context, prompt, AI call, approval panel, late import** - `31d4d15` (feat)

**Plan metadata:** (committed with SUMMARY/STATE/ROADMAP update)

## Files Created/Modified

- `components/editor_panel.py` - Added CITATION_PROMPT_TEMPLATE, MAX_CONTENT_CHARS, _build_doc_context(), citation approval panel, and อ้างอิงอัตโนมัติ button with full guard/call/approval flow

## Decisions Made

- Approval panel placed ABOVE the button (rendered when citation_ai_result is in session state before the button row) so confirm/cancel are visible before the button on rerun
- Late import of stream_answer inside the cite_btn handler — consistent with all other button handlers in editor_panel.py
- original_content captured at AI-call time (not at confirm time) since editor may change between call and confirm; stored in citation_ai_result for the expander preview

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Phase 10 (auto-citation) is now complete — all planned phases executed
- The application is feature-complete for v1.0 milestone

## Known Stubs

None — all functionality is wired to live data from doc_list session state and stream_answer service.

## Self-Check: PASSED

- components/editor_panel.py exists and was modified (113 insertions)
- Commit 31d4d15 exists in git log

---
*Phase: 10-auto-citation*
*Completed: 2026-03-25*
