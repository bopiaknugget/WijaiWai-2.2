# Phase 4: editor-workspace - Context

**Gathered:** 2026-03-24
**Status:** Ready for planning

<domain>
## Phase Boundary

Build `components/editor_panel.py` — the center column editor workspace. This includes:
- `st.text_area()` as the writing surface with Sarabun font injection
- AI action buttons (ขยายข้อความ, สรุปข้อความ, แก้ไขข้อความ) that act on full editor content
- Right-click context-menu bubble for inline text editing (replace selected text) and content insertion (append to empty space)
- Custom instruction capability wired into the existing chat panel as a second tab
- Empty/error state handling for all AI actions

Editor AI actions use the same Phase 3 RAG pipeline (`stream_answer()`). Chat panel gains a toggle-tab for "Custom Instruction" mode alongside existing "Answering" mode.

</domain>

<decisions>
## Implementation Decisions

### Editor Interaction Model (Right-Click Bubble)
- **Right-click on selected text → Edit+Replace**: bubble prompt appears asking `"ต้องการแก้ไข content นี้อย่างไร?"` → user types request → AI replaces the highlighted text with streaming output
- **Right-click on empty space → Append**: bubble prompt appears asking `"ต้องการเพิ่ม content อะไร?"` → user types request → AI appends content at cursor position with streaming output
- Implementation: use `st.components.v1.html()` to render a JavaScript-powered textarea component that:
  - Intercepts `contextmenu` events on the textarea
  - Shows a floating bubble `<input>` near the cursor position
  - Passes `{selection_text, cursor_position, instruction, mode}` to Streamlit session state via `st.session_state` update through a hidden Streamlit component bridge
  - On receiving the result, updates the visible `st.session_state.editor_content` and triggers `st.rerun()`
- The JS component syncs its text content bidirectionally with `st.session_state.editor_content`

### Chat Panel Dual-Mode (Toggle-Tab)
- Chat panel (`components/chat_panel.py`) gains two tabs using `st.tabs()`:
  - **Tab 1 — "แชทถาม-ตอบ"**: existing Phase 3 RAG answering code (unchanged logic)
  - **Tab 2 — "คำสั่งพิเศษ"**: custom instruction mode for editing overall editor content
- Custom instruction mode:
  - `st.text_area()` input for the user's instruction (e.g., "ปรับโทนเสียงให้เป็นทางการ")
  - On submit: sends `instruction + st.session_state.editor_content` to OpenThaiGPT RAG pipeline
  - AI response replaces `st.session_state.editor_content` (full content edit, not append)
  - Uses the same `stream_answer()` API from Phase 3 with a custom system prompt focused on editing
  - Result streamed via `st.write_stream()` in the tab, then written to session state

### AI Action Buttons (Editor Panel)
- Three buttons arranged horizontally in editor_panel.py:
  - **"ขยายข้อความ"** — expand/elaborate; result REPLACES `st.session_state.editor_content`
  - **"สรุปข้อความ"** — summarize; result REPLACES `st.session_state.editor_content`
  - **"แก้ไขข้อความ"** — general edit/polish; result REPLACES `st.session_state.editor_content`
- Each button calls `stream_answer()` with the current editor content + a fixed instruction prompt for that action type
- Streaming result rendered via `st.write_stream()` in a placeholder within the editor panel
- After streaming completes: `st.session_state.editor_content = streamed_result` → `st.rerun()`

### Empty / Error States
- **Empty editor content + button click**: show `st.warning("กรุณาใส่ข้อความในตัวแก้ไขก่อน")` — do NOT call AI
- **Empty custom instruction + submit**: show `st.warning("กรุณาใส่คำสั่งก่อน")` — do NOT call AI
- **Empty bubble input + confirm**: dismiss the bubble without calling AI (no warning needed — user just closed it)
- **AI call failure mid-stream**: catch exceptions, show `st.error("เกิดข้อผิดพลาดในการเรียก AI — กรุณาลองใหม่อีกครั้ง")` — discard any partial content, do NOT write to editor_content
- **Streaming interruption (partial write)**: only update `st.session_state.editor_content` AFTER stream completes successfully — never partial writes

### Sarabun Font for Editor
- Inject `@import url('Sarabun')` via `st.markdown(unsafe_allow_html=True)` scoped to the editor text area
- Sarabun is the EDITOR font — global Prompt/Montserrat fonts (Phase 2) are unchanged for the rest of the app
- CSS targets `textarea[data-testid="stTextArea"]` or a wrapper `div` with a custom class

### Claude's Discretion
- Exact CSS for the floating bubble (position, width, border-radius, z-index)
- System prompt wording for each action type (ขยาย / สรุป / แก้ไข / custom instruction)
- Whether to use `st.spinner()` or button disable-state during AI generation in editor panel
- Exact JS implementation of the component bridge for bidirectional sync with session_state
- Temperature and max_tokens for editor AI actions (suggested: temperature=0.5, max_tokens=2048)

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### API & Core Constraints
- `CLAUDE.md` — Hard constraints: pure Python only, no OpenAI SDK, sync requests, "apikey" header, Pinecone Inference API only; st.text_area() for editor (locked)
- `content_generator.py.example` — Canonical OpenThaiGPT call pattern: "apikey" header, "/model" model name, requests.post, think-tag parsing
- `.env.example` — All credentials (OPENTHAIGPT_API_KEY, OPENTHAIGPT_URL, PINECONE_API_KEY)

### Phase 3 Services (reuse directly)
- `backend/services/rag.py` — `stream_answer(query, doc_list)` → (generator, state_dict, citations) — editor AI actions call this with editor content as the query
- `components/chat_panel.py` — Existing chat panel; Phase 4 adds `st.tabs()` wrapper and second tab; existing code moves inside Tab 1

### Existing App Shell
- `app.py` — `col_editor` already has stub `st.text_area("เนื้อหา", key="editor_content", height=400)`; Phase 4 replaces this stub with `render_editor_panel()` from `components/editor_panel.py`
- `components/upload_panel.py` — Pattern for render function structure, late imports inside function

### User Requirements (_myeditor.md answers)
- `_myeditor.md` — User-provided answers to all editor panel questions: right-click bubble interaction model, chat dual-mode, empty/error state behavior (PRIMARY SOURCE for this phase)

### Requirements
- `.planning/REQUIREMENTS.md` — REQ-026 through REQ-031 (Editor Workspace requirements)

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `backend/services/rag.py` `stream_answer(query, doc_list)`: returns (generator, state_dict, citations) — editor action buttons call this exactly like chat does; custom instruction mode passes editor_content as additional context
- `components/chat_panel.py` `render_chat_panel()`: will be refactored to wrap existing logic inside `st.tabs()` Tab 1; Tab 2 is the new Custom Instruction panel
- `app.py` col_editor stub: `st.text_area("เนื้อหา", key="editor_content", height=400)` — replace with `render_editor_panel()` call

### Established Patterns
- Late imports inside render functions (established in upload_panel.py and chat_panel.py) — editor_panel.py follows same pattern
- `st.session_state` for all cross-rerun state (`editor_content`, `editor_title`)
- `st.write_stream()` for token streaming (established in chat_panel.py)
- Thai-language UI copy for all user-facing text (established throughout)
- Only update session_state AFTER successful stream completion — no partial writes (pattern from chat_panel.py)

### Integration Points
- `app.py` `with col_editor:` — import and call `render_editor_panel()` from `components/editor_panel.py`; replace the existing stub code
- `components/chat_panel.py` — wrap existing `render_chat_panel()` content in `st.tabs()`; add Tab 2 (Custom Instruction); Tab 2 reads `st.session_state.editor_content` and writes back to it
- `st.session_state.editor_content` — shared between editor_panel.py (reads/writes) and chat_panel.py custom instruction tab (reads/writes)
- `st.session_state.doc_list` — passed to `stream_answer()` for RAG context retrieval

</code_context>

<specifics>
## Specific Ideas

- Right-click bubble prompt text (Thai): "ต้องการแก้ไข content นี้อย่างไร?" (for selected text) and "ต้องการเพิ่ม content อะไร?" (for empty space)
- The floating bubble is a small text input with a confirm button — NOT a full chat window
- Custom instruction tab does a FULL editor content replace, not append (user editing overall tone/structure)
- Action buttons (ขยาย/สรุป/แก้ไข) also do full replace — streaming result shown inline before committing
- Chat dual-mode uses one chatbox layout — the tab determines which mode is active

</specifics>

<deferred>
## Deferred Ideas

- None — all items from _myeditor.md are within Phase 4 scope

</deferred>

---

*Phase: 04-editor-workspace*
*Context gathered: 2026-03-24*
