---
phase: 09-expert-review
plan: "01"
subsystem: ui
tags: [streamlit, editor, review, openthaigpt, rag, thai]

# Dependency graph
requires:
  - phase: 04-editor-workspace
    provides: editor_panel.py, _editor_pending staging-key pattern, stream_answer integration
  - phase: 03-rag-chat-pipeline
    provides: stream_answer() 3-tuple API
provides:
  - Expert review button (ตรวจงาน) centered below editor
  - Structured academic review with score, colored strengths/weaknesses
  - One-click revision apply via แก้ไขตามคำแนะนำ button
  - _render_review_html() helper for color-coded display
affects: []

# Tech tracking
tech-stack:
  added: []
  patterns:
    - Review result stored in session_state before rerun, rendered on next pass
    - _review_apply_pending flag triggers AI revision call before UI render
    - All editor writes use _editor_pending staging key to avoid StreamlitAPIException

key-files:
  created: []
  modified:
    - components/editor_panel.py

key-decisions:
  - "Review result rendered via st.markdown(unsafe_allow_html=True) with _render_review_html() post-processing — no new st.text_area widget needed"
  - "Empty editor guard uses .strip() so whitespace-only content is treated as empty"
  - "_review_apply_pending checked and popped before review_result re-read — ensures revision fires exactly once per click"
  - "stream_answer called with empty doc_list ([]) for review and revision — pure AI judgment, no RAG retrieval"

patterns-established:
  - "Pattern: pending-flag + pop() before render ensures AI actions run once and cleanly reset"

requirements-completed: []

# Metrics
duration: 5min
completed: 2026-03-25
---

# Phase 09 Plan 01: Expert Review Button Summary

**Streamlit ตรวจงาน expert review button with structured Thai academic scoring, green/red color-coded feedback display, and one-click revision via แก้ไขตามคำแนะนำ**

## Performance

- **Duration:** 5 min
- **Started:** 2026-03-25T05:52:36Z
- **Completed:** 2026-03-25T05:57:00Z
- **Tasks:** 4
- **Files modified:** 1

## Accomplishments

- Added REVIEW_SYSTEM prompt that constrains AI output to score + strengths + weaknesses + overall recommendation
- _render_review_html() applies green (#16a34a/#15803d) to strengths and red (#dc2626/#b91c1c) to weaknesses by scanning line headers
- Centered ตรวจงาน button with empty-content guard showing Thai warning without triggering AI call
- แก้ไขตามคำแนะนำ button loads revised text into editor via _editor_pending staging key; ปิด button clears panel cleanly

## Task Commits

All four tasks implemented in a single atomic commit:

1. **Tasks 1-4: ตรวจงาน button + review prompt + color panel + revision flow** - `7989c6b` (feat)

## Files Created/Modified

- `components/editor_panel.py` - REVIEW_SYSTEM constant, _render_review_html() helper, review button + result panel + revision flow appended to render_editor_panel()

## Decisions Made

- stream_answer called with empty doc_list for both review and revision — expert review is purely AI judgment, not RAG retrieval
- _review_apply_pending popped before review_result is re-read to ensure revision executes exactly once even across Streamlit reruns
- Color-coded output uses line-by-line header detection rather than full regex to keep implementation simple and robust for Thai text

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Phase 09 complete. Expert review fully functional in editor panel.
- No blockers for subsequent phases.

---
*Phase: 09-expert-review*
*Completed: 2026-03-25*
