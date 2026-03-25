---
phase: 03-rag-chat-pipeline
plan: 02
subsystem: chat-ui
tags: [streamlit, chat, rag, streaming, session-state]
dependency_graph:
  requires: [03-01]
  provides: [chat-panel-ui, rag-wiring]
  affects: [app.py, components/chat_panel.py]
tech_stack:
  added: []
  patterns: [st.write_stream, st.chat_message, st.chat_input, st.empty-placeholder, late-import]
key_files:
  created:
    - components/chat_panel.py
  modified:
    - app.py
decisions:
  - "Late import of stream_answer inside render_chat_panel() — matches upload_panel.py pattern; prevents Pinecone SDK init at module load time"
  - "st.empty() placeholder before st.chat_message('assistant') — allows think-tag expander to render above response after st.write_stream() completes"
  - "chat_generating flag in session state disables st.chat_input during generation — prevents duplicate submissions"
  - "tokens_str defaults to 'Tokens: — / —' when usage dict absent — avoids empty caption"
metrics:
  duration: "71 seconds"
  completed_date: "2026-03-24"
  tasks_completed: 2
  files_changed: 2
---

# Phase 03 Plan 02: Chat Panel UI Summary

Streaming chat UI panel (components/chat_panel.py) created and wired into app.py, connecting the orphaned stream_answer() RAG service to the Streamlit three-column layout.

## What Was Built

### Task 1: components/chat_panel.py (commit: ee1727f)

Single public function `render_chat_panel()` implementing the full streaming chat experience:

- **Session state init**: Initializes `chat_messages = []` on first render (REQ-025)
- **History rendering**: Loops `st.session_state.chat_messages`, renders user messages with `st.chat_message("user")` and assistant messages with `st.chat_message("assistant")` — includes think expander, citations, and token caption from saved state
- **Chat input**: `st.chat_input()` with `disabled=st.session_state.get("chat_generating", False)` (REQ-017)
- **RAG call**: `gen, state, citations = stream_answer(user_query, doc_list)` — 3-tuple pattern from rag.py
- **Streaming**: `response_text = st.write_stream(gen)` renders tokens as they arrive (REQ-020)
- **Think-tag**: `st.empty()` placeholder placed before `st.chat_message("assistant")`, filled with `st.expander("ความคิด")` after stream completes (REQ-021)
- **Token usage**: `state["usage"]` read post-stream, formatted as `"Tokens: N input / M output"` caption (REQ-022)
- **Citations**: Each citation string from `citations` list rendered as `st.caption()` (REQ-023)
- **Persistence**: Both user and assistant messages appended to `st.session_state.chat_messages` with all fields (REQ-024, REQ-025)

### Task 2: app.py wiring (commit: 4e13898)

- Added `from components.chat_panel import render_chat_panel` import
- Replaced col_chat Phase 3 placeholder (`st.header + st.caption`) with `render_chat_panel()` call
- The existing `sys.path.insert(0, "backend/")` ensures late import of `services.rag` resolves correctly

## Verification Results

All 6 VERIFICATION.md gaps closed:
1. `st.chat_input()` captures user query — REQ-017
2. `st.write_stream()` streams AI response tokens — REQ-020
3. Think-tag expander renders above response via `st.empty()` — REQ-021
4. Token usage shown as `st.caption()` — REQ-022
5. Citations displayed as `st.caption()` list — REQ-023
6. Chat history persists in `st.session_state.chat_messages` — REQ-024, REQ-025

Import checks: `from components.chat_panel import render_chat_panel` exits 0. `ast.parse(app.py)` exits 0.

## Deviations from Plan

None — plan executed exactly as written.

## Known Stubs

None. All data flows are wired: `stream_answer()` provides real RAG data, `doc_list` from session state drives retrieval, `chat_messages` persists all conversation history.

## Commits

| Task | Commit | Files | Description |
|------|--------|-------|-------------|
| 1 | ee1727f | components/chat_panel.py | Create chat_panel.py with streaming RAG chat UI |
| 2 | 4e13898 | app.py | Wire render_chat_panel() into col_chat column |

## Self-Check: PASSED
