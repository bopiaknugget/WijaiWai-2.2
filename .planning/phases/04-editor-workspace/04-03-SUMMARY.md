---
plan: 04-03
phase: 04-editor-workspace
status: complete
completed: 2026-03-24
commit: ae20653
---

# Summary — 04-03: Right-Click Bubble JS Component

## What Was Built

Right-click context-menu bubble added to `components/editor_panel.py` via `st.components.v1.declare_component("right_click_editor")`. The native `st.text_area` is replaced by a custom JS textarea iframe with full bidirectional sync.

## Implementation Details

**JS Component (`_INDEX_HTML` inline string → written to temp dir):**
- `<textarea>` styled with Prompt font, 100% width, 380px min-height
- `contextmenu` event handler — prevents browser default, detects edit vs append mode
- Edit mode (text selected): bubble label "ต้องการแก้ไข content นี้อย่างไร?"
- Append mode (no selection): bubble label "ต้องการเพิ่ม content อะไร?"
- `cmd_id` counter — incremented per confirm, sent to Python for deduplication
- `write_epoch` prop — JS only overwrites editor when epoch increases (prevents mid-typing clobber)
- `setComponentValue({type: "sync", text})` on every input keystroke
- `setComponentValue({type: "bubble", cmd_id, mode, selection_text, cursor_position, instruction})` on confirm
- Escape key + click outside + Cancel button all dismiss bubble
- Enter key in bubble input triggers confirm

**Python handler (`_handle_bubble_submit`):**
- Skips empty instruction (dismiss without AI call)
- Edit mode: `stream_answer("แก้ไขข้อความ... {instruction}\n\n{selection_text}", doc_list)`
- Append mode: `stream_answer("เขียนเนื้อหา... {instruction}", doc_list)`
- AI result stored in `st.session_state["editor_ai_result"]` — NOT written directly to `editor_content`

**AI Result Panel (below editor buttons):**
- Shows streamed result in `st.container(border=True)` with mode label + instruction caption
- "ยืนยันการแก้ไข" button: position-based replace (primary), text-match replace (fallback), append fallback
- On confirm: uses `_editor_pending` + `_editor_write_epoch` + `_inhibit_sync` staging pattern
- "ล้างผลลัพธ์" button: clears result without applying

**Additional decision vs plan spec:**
- AI result is shown in a review panel rather than applied immediately — user must confirm before editor_content changes. This avoids destructive overwrites on accidental right-clicks.

## Key Files

- `components/editor_panel.py` — all changes (module-level component, `_get_editor_component()`, `_handle_bubble_submit()`, result panel in `render_editor_panel()`)

## Key Decisions Locked

| Decision | Rationale |
|----------|-----------|
| `cmd_id` deduplication on bubble submit | Streamlit custom components re-send last value on every rerun; without dedup, one bubble confirm fires the AI handler on every subsequent rerun |
| `write_epoch` prop for JS ↔ Python sync | Prevents stale Streamlit re-render from overwriting editor mid-typing |
| AI result shown in review panel, not applied immediately | Prevents accidental destructive edits from stray right-clicks |
| `_inhibit_sync` flag on confirm | Discards the stale JS `sync` echo that arrives after a Python-side pending write |

## Self-Check: PASSED
