---
phase: 07-document-toolbar
plan: "01"
subsystem: ui
tags: [streamlit, python-docx, pdfminer, file-io, editor, toolbar]

# Dependency graph
requires:
  - phase: 04-editor-workspace
    provides: editor_panel.py with JS component, _editor_pending staging key, write_epoch sync

provides:
  - 4-button toolbar row (นำเข้า / ส่งออก / บันทึก / โหลด) above editor title
  - Import: TXT/DOCX/PDF parsed and loaded into editor via staging-key pattern
  - Export: in-memory DOCX build with st.download_button (no server round-trip)
  - Save/Save As: JSON file persistence to saves/ directory with slug naming
  - Load: selectbox-based restore from saves/*.json into editor

affects: [future phases using editor_content, any file-management extensions]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - _toolbar_mode state flag dispatches toolbar panel rendering
    - _do_save() centralizes save logic for both Save and Save As flows
    - Late import of docx/pdfminer inside toolbar handler functions (avoids module-load side effects)
    - _editor_pending + _editor_write_epoch epoch pattern reused for all editor writes (import/load)

key-files:
  created: []
  modified:
    - components/editor_panel.py

key-decisions:
  - "All toolbar panels rendered inline in same rerun cycle (no full-page navigation)"
  - "Export uses st.download_button inline (no rerun needed) — panel stays open for close"
  - "Save As uses slug() to produce filesystem-safe filenames from Thai/English titles"
  - "saves/ directory already in .gitignore — no change needed"
  - "Late imports of python-docx and pdfminer inside handler functions per existing component pattern"

patterns-established:
  - "_toolbar_mode: None|'import'|'export'|'save_as'|'load' dispatches correct panel in render_editor_panel()"
  - "_save_filename slug persists across reruns to enable direct Save (overwrite) without Save As dialog"

requirements-completed: []

# Metrics
duration: 2min
completed: "2026-03-25"
---

# Phase 07 Plan 01: Document Toolbar Summary

**Four-button file management toolbar (import TXT/DOCX/PDF, export DOCX, save/load JSON) added above the editor title using Streamlit-native widgets and existing parser libraries.**

## Performance

- **Duration:** 2 min
- **Started:** 2026-03-25T05:09:47Z
- **Completed:** 2026-03-25T05:11:51Z
- **Tasks:** 6
- **Files modified:** 1

## Accomplishments

- Toolbar row with 4 buttons renders above editor title inside `render_editor_panel()` without breaking existing AI result panels below
- Import: TXT decoded as UTF-8, DOCX via python-docx, PDF via pdfminer.six — all written to editor using `_editor_pending` + epoch staging key
- Export: in-memory DOCX generated from `editor_content` and delivered via `st.download_button` with correct MIME type
- Save: `saves/<slug>.json` written with `{title, content, saved_at}`; direct overwrite when `_save_filename` is set, Save As dialog otherwise
- Load: scans `saves/*.json`, shows selectbox, restores content and title via staging-key pattern

## Task Commits

All tasks implemented in one atomic commit:

1. **Tasks 1-6: Toolbar layout + Import + Export + Save + Load + requirements check** - `5fa0ef5` (feat)

**Plan metadata:** (created in final commit below)

## Files Created/Modified

- `C:/Users/USER/Desktop/WijaiWai-2.2/components/editor_panel.py` - Added 248 lines: `_slug()`, `_ensure_saves_dir()`, `_toolbar_import()`, `_toolbar_export()`, `_toolbar_save_as()`, `_do_save()`, `_toolbar_load()`, and toolbar dispatch block in `render_editor_panel()`

## Decisions Made

- Grouped all 6 tasks into one commit since they are functionally inseparable (all in the same file)
- `_toolbar_mode` flag dispatches the correct inline panel; toggling to `None` collapses panel after action
- `_save_filename` slug stored in session state persists across reruns for direct overwrite Save
- `_do_save()` accepts an optional filename override so Save As flow can pass user-entered name
- Export panel shows download button plus a "ปิด" button to collapse (no extra rerun of button row needed)

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Phase 07 complete. Document toolbar is fully functional.
- Editor now supports full file round-trip: import source docs, work on them, save progress, load later.
- No blockers for subsequent phases.

## Self-Check: PASSED

- `C:/Users/USER/Desktop/WijaiWai-2.2/components/editor_panel.py` — FOUND
- Commit `5fa0ef5` — FOUND

---
*Phase: 07-document-toolbar*
*Completed: 2026-03-25*
