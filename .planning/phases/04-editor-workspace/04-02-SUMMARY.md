---
phase: 04-editor-workspace
plan: "02"
subsystem: ui
tags: [streamlit, chat, tabs, custom-instruction, session-state, apptest]

# Dependency graph
requires:
  - phase: 04-editor-workspace
    plan: "01"
    provides: render_editor_panel() with _editor_pending staging key pattern
  - phase: 03-rag-chat-pipeline
    provides: stream_answer() 3-tuple API (generator, state, citations)
provides:
  - components/chat_panel.py with dual-mode st.tabs() — Tab 1 RAG chat, Tab 2 custom instruction
  - Tab 2 writes AI result to _editor_pending staging key (not editor_content directly)
  - TestCustomInstruction class with 3 AppTest tests
affects: [04-03]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - st.tabs() with key="chat_mode_tabs" for tab persistence across reruns
    - _editor_pending staging key applied from chat_panel.py Tab 2 (same pattern as editor_panel.py)

key-files:
  created: []
  modified:
    - components/chat_panel.py
    - tests/test_editor_panel.py

key-decisions:
  - "_editor_pending staging key in Tab 2: Tab 2 must use _editor_pending (not editor_content) when writing AI result, because st.text_area(key='editor_content') in editor_panel.py is already instantiated when the Tab 2 submit handler runs — direct write raises StreamlitAPIException"
  - "st.tabs(key='chat_mode_tabs'): key parameter persists active tab selection across reruns; without it, submitting Tab 2 would jump back to Tab 1 on rerun"

requirements-completed: [REQ-030]

# Metrics
duration: 5min
completed: 2026-03-24
---

# Phase 4 Plan 2: Dual-mode Chat Panel Summary

**Dual-mode chat panel with st.tabs(): Tab 1 preserves existing RAG chat, Tab 2 adds custom instruction that rewrites editor content via stream_answer using _editor_pending staging key**

## Performance

- **Duration:** 5 min
- **Started:** 2026-03-24T12:41:38Z
- **Completed:** 2026-03-24T12:46:04Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments
- Added `st.tabs(["แชทถาม-ตอบ", "คำสั่งพิเศษ"], key="chat_mode_tabs")` to `render_chat_panel()`
- Tab 1 wraps all existing RAG chat code (history, chat_input, stream_answer, think-tag expander, citations, tokens) — zero regression
- Tab 2 provides instruction text area, submit button, empty guards (Thai warnings), and AI rewrite via stream_answer
- Applied `_editor_pending` staging key pattern in Tab 2 to avoid Streamlit widget-key conflict
- Added `TestCustomInstruction` class with 3 passing AppTest tests to `test_editor_panel.py`
- Full suite: 29 pass (pre-existing failures unchanged)

## Task Commits

Each task was committed atomically:

1. **Task 1: Add st.tabs() dual-mode to chat_panel.py** - `df4124a` (feat)
2. **Task 1 (Rule 1 Bug Fix): Use _editor_pending staging key** - `73ee499` (fix)
3. **Task 2: Add TestCustomInstruction to test_editor_panel.py** - `8dc87ec` (test)

## Files Created/Modified
- `components/chat_panel.py` — Wrapped in st.tabs(); Tab 1 = existing RAG chat; Tab 2 = custom instruction with _editor_pending write + st.rerun()
- `tests/test_editor_panel.py` — Added TestCustomInstruction class (3 tests)

## Decisions Made
- Used `_editor_pending` staging key instead of direct `editor_content` write. The editor_panel.py `st.text_area(key="editor_content")` is instantiated when the app renders center column (before chat panel Tab 2 submit handler runs). Direct write raises `StreamlitAPIException`. The `_editor_pending` key is consumed at the top of `render_editor_panel()` on the next rerun, before widget instantiation.
- `key="chat_mode_tabs"` on `st.tabs()` ensures active tab persists across reruns triggered by submit + st.rerun(). Without the key, Streamlit resets to Tab 1 after rerun, giving bad UX.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fixed widget-key conflict: use _editor_pending staging key in Tab 2**
- **Found during:** Task 1 (post-write integration test)
- **Issue:** Plan specified `st.session_state.editor_content = result` in Tab 2 submit handler. This raises `StreamlitAPIException: st.session_state.editor_content cannot be modified after the widget with key editor_content is instantiated` — the text_area in editor_panel.py is already rendered when Tab 2 runs
- **Fix:** Changed to `st.session_state["_editor_pending"] = result` + `st.rerun()`. The `_editor_pending` key is consumed at the top of `render_editor_panel()` (line 47-48 of editor_panel.py) before the text_area widget renders
- **Files modified:** `components/chat_panel.py`
- **Commit:** `73ee499`

---

**Total deviations:** 1 auto-fixed (Rule 1 — Bug)
**Impact on plan:** Required fix for correctness — without it, Tab 2 would always throw an exception when submitting a custom instruction. The `_editor_pending` staging key pattern was already established in 04-01 and documented; Tab 2 simply needed to follow the same pattern.

## Known Stubs

None — Tab 2 is fully wired: stream_answer is called with the instruction + editor content, result is written to _editor_pending, editor panel consumes it on rerun.

## Self-Check: PASSED

- FOUND: components/chat_panel.py
- FOUND: tests/test_editor_panel.py — class TestCustomInstruction present
- FOUND commit: df4124a (feat — Task 1)
- FOUND commit: 73ee499 (fix — Rule 1 bug fix)
- FOUND commit: 8dc87ec (test — Task 2)

---
*Phase: 04-editor-workspace*
*Completed: 2026-03-24*
