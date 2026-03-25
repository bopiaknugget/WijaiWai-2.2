# Phase 4: editor-workspace - Research

**Researched:** 2026-03-24
**Domain:** Streamlit UI components — text editor, custom HTML/JS component bridge, st.tabs(), streaming AI actions
**Confidence:** HIGH

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**Editor Interaction Model (Right-Click Bubble)**
- Right-click on selected text → Edit+Replace: bubble prompt "ต้องการแก้ไข content นี้อย่างไร?" → AI replaces highlighted text with streaming output
- Right-click on empty space → Append: bubble prompt "ต้องการเพิ่ม content อะไร?" → AI appends content at cursor position with streaming output
- Implementation: `st.components.v1.html()` renders a JavaScript-powered textarea that intercepts `contextmenu` events, shows a floating bubble `<input>`, passes `{selection_text, cursor_position, instruction, mode}` to Streamlit via session state through a hidden Streamlit component bridge, updates `st.session_state.editor_content`, triggers `st.rerun()`
- JS component syncs its text content bidirectionally with `st.session_state.editor_content`

**Chat Panel Dual-Mode (Toggle-Tab)**
- Chat panel gains two tabs using `st.tabs()`: Tab 1 "แชทถาม-ตอบ" (existing Phase 3 RAG code unchanged) and Tab 2 "คำสั่งพิเศษ" (custom instruction mode)
- Custom instruction mode: `st.text_area()` input → sends `instruction + editor_content` to OpenThaiGPT RAG pipeline → AI response REPLACES `st.session_state.editor_content` (full replace, not append)
- Uses `stream_answer()` from Phase 3 with a custom system prompt focused on editing
- Result streamed via `st.write_stream()` in the tab, then written to session state

**AI Action Buttons (Editor Panel)**
- Three buttons horizontal in editor_panel.py: "ขยายข้อความ", "สรุปข้อความ", "แก้ไขข้อความ"
- Each calls `stream_answer()` with editor content + fixed instruction prompt — result REPLACES `st.session_state.editor_content`
- Streaming result rendered via `st.write_stream()` in a placeholder within editor panel
- After streaming completes: `st.session_state.editor_content = streamed_result` → `st.rerun()`

**Empty / Error States**
- Empty editor + button click: `st.warning("กรุณาใส่ข้อความในตัวแก้ไขก่อน")` — do NOT call AI
- Empty custom instruction + submit: `st.warning("กรุณาใส่คำสั่งก่อน")` — do NOT call AI
- Empty bubble input + confirm: dismiss bubble without AI call (no warning)
- AI call failure mid-stream: `st.error("เกิดข้อผิดพลาดในการเรียก AI — กรุณาลองใหม่อีกครั้ง")` — discard partial content, do NOT write to editor_content
- Streaming interruption: only update `st.session_state.editor_content` AFTER stream completes successfully — never partial writes

**Sarabun Font for Editor**
- Inject `@import url('Sarabun')` via `st.markdown(unsafe_allow_html=True)` scoped to the editor text area
- Sarabun is the EDITOR font — global Prompt/Montserrat fonts (Phase 2) unchanged
- CSS targets `textarea[data-testid="stTextArea"]` or a wrapper div with custom class

### Claude's Discretion
- Exact CSS for the floating bubble (position, width, border-radius, z-index)
- System prompt wording for each action type (ขยาย / สรุป / แก้ไข / custom instruction)
- Whether to use `st.spinner()` or button disable-state during AI generation in editor panel
- Exact JS implementation of the component bridge for bidirectional sync with session_state
- Temperature and max_tokens for editor AI actions (suggested: temperature=0.5, max_tokens=2048)

### Deferred Ideas (OUT OF SCOPE)
- None — all items from _myeditor.md are within Phase 4 scope
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| REQ-026 | Center panel is a text editor workspace using st.text_area(); content stored in st.session_state.editor_content | App stub exists in app.py lines 129-134; replaces with render_editor_panel() |
| REQ-027 | Editor shows Sarabun Thai font via injected CSS (st.markdown with unsafe_allow_html) | CSS selector `textarea[data-testid="stTextArea"]` confirmed viable pattern |
| REQ-028 | User can trigger AI actions via buttons: "ขยายข้อความ", "สรุปข้อความ", "แก้ไขข้อความ" | st.button() + stream_answer() reuse pattern established in chat_panel.py |
| REQ-029 | AI-generated editor content is inserted into st.session_state.editor_content and editor re-renders | st.rerun() pattern established; write-after-stream-complete pattern from chat_panel.py |
| REQ-030 | User can type a custom instruction for the AI to act on the editor content | st.tabs() + second tab with st.text_area() for instruction input |
| REQ-031 | AI editor actions use the same RAG pipeline (retrieve context → generate with OpenThaiGPT) | stream_answer(query, doc_list) reused directly — no service changes needed |
</phase_requirements>

---

## Summary

Phase 4 builds `components/editor_panel.py` and refactors `components/chat_panel.py`. Both are pure Streamlit Python with one custom HTML/JS component for the right-click bubble. The service layer (rag.py) is reused without modification.

The key technical challenge is the right-click context-menu bubble. Streamlit 1.55 provides two mechanisms for embedding JS: `st.components.v1.html()` (one-way, renders iframe, no return value) and `st._bidi_component()` (bidirectional, available in 1.55 but undocumented public API). The locked decision is to use `st.components.v1.html()` with a Streamlit component bridge — meaning the JS must write values into a **hidden Streamlit input widget** that the Python layer reads on rerun. The practical pattern is: JS writes to a hidden `st.text_input` via `Streamlit.setComponentValue` in a `declare_component` wrapper, OR the JS posts a `postMessage` to the parent Streamlit frame, which a secondary polling widget reads. The simplest proven pattern for this version is to use `declare_component` to create a real custom component that can pass `{selection_text, cursor_position, instruction, mode}` back to Python via `Streamlit.setComponentValue`.

The chat dual-mode is straightforward: wrap existing `render_chat_panel()` content in `st.tabs(["แชทถาม-ตอบ", "คำสั่งพิเศษ"])`, existing code moves inside Tab 1 unchanged, Tab 2 is new. The `st.tabs()` API in Streamlit 1.55 accepts a list of strings and returns a list of context managers.

**Primary recommendation:** Build the right-click bubble using `st.components.v1.declare_component` (inline, no separate server) with the component HTML/JS embedded as a string. This is the only supported bidirectional bridge in Streamlit 1.55. For action buttons and custom instruction, use plain `st.write_stream()` + session state write + `st.rerun()` as established in Phase 3.

---

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| streamlit | 1.55.0 (installed) | UI framework — st.tabs, st.text_area, st.write_stream, st.rerun | Already installed, all required APIs present |
| streamlit.components.v1 | (bundled with 1.55) | Custom JS component bridge for right-click bubble | Only supported bidirectional JS↔Python mechanism in Streamlit |
| requests (sync) | (installed) | OpenThaiGPT API calls — follow content_generator.py.example | Locked constraint from CLAUDE.md |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| backend/services/rag.py | (phase 3, exists) | stream_answer(query, doc_list) — RAG pipeline reuse | Called by all AI action buttons and custom instruction tab |
| Google Fonts Sarabun | (CDN) | Thai script font for the editor textarea | Injected via @import in CSS |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| declare_component (bidirectional) | st._bidi_component | _bidi_component is internal API; declare_component is stable public API — use declare_component |
| declare_component | st.components.v1.html (one-way only) | html() has no return value; cannot pass bubble input back to Python — only suitable for display |
| st.rerun() after stream | st.experimental_rerun() | experimental_rerun is deprecated in 1.55; use st.rerun() |

**Installation:** No new packages required. All dependencies already in requirements.txt.

---

## Architecture Patterns

### Recommended Project Structure
```
components/
├── editor_panel.py       # NEW — render_editor_panel(); st.text_area + action buttons + right-click bubble
├── chat_panel.py         # MODIFIED — wrap existing code in st.tabs(); add Tab 2 custom instruction
└── upload_panel.py       # UNCHANGED
```

### Pattern 1: AI Action Button → Stream → Replace Editor Content

**What:** Button click calls `stream_answer()` with editor content as query, streams result to a placeholder, then replaces `st.session_state.editor_content` after stream completes.

**When to use:** For all three action buttons (ขยาย / สรุป / แก้ไข).

**Example:**
```python
# Source: established pattern from chat_panel.py (Phase 3)
if st.button("ขยายข้อความ"):
    content = st.session_state.get("editor_content", "").strip()
    if not content:
        st.warning("กรุณาใส่ข้อความในตัวแก้ไขก่อน")
    else:
        gen, state, _citations = stream_answer(
            f"ขยายข้อความต่อไปนี้ให้ละเอียดและครบถ้วนมากขึ้น:\n\n{content}",
            st.session_state.get("doc_list", [])
        )
        with st.spinner("กำลังขยายข้อความ..."):
            try:
                result = st.write_stream(gen)
                st.session_state.editor_content = result
                st.rerun()
            except Exception:
                st.error("เกิดข้อผิดพลาดในการเรียก AI — กรุณาลองใหม่อีกครั้ง")
```

### Pattern 2: st.tabs() for Chat Panel Dual-Mode

**What:** Wrap existing render_chat_panel() content in Tab 1; Tab 2 is new custom instruction.

**When to use:** When adding the Custom Instruction mode to the existing chat panel.

**Example:**
```python
# Source: Streamlit 1.55 st.tabs() API (verified locally)
tab_chat, tab_custom = st.tabs(["แชทถาม-ตอบ", "คำสั่งพิเศษ"])

with tab_chat:
    # [existing Phase 3 chat code — moved here unchanged]
    pass

with tab_custom:
    st.markdown("**คำสั่งพิเศษสำหรับแก้ไขเนื้อหา**")
    instruction = st.text_area("พิมพ์คำสั่ง...", key="custom_instruction_input", height=100)
    if st.button("ส่งคำสั่ง", key="custom_instruction_submit"):
        content = st.session_state.get("editor_content", "").strip()
        if not instruction.strip():
            st.warning("กรุณาใส่คำสั่งก่อน")
        elif not content:
            st.warning("กรุณาใส่ข้อความในตัวแก้ไขก่อน")
        else:
            query = f"{instruction}\n\nเนื้อหาปัจจุบัน:\n{content}"
            gen, state, _citations = stream_answer(query, st.session_state.get("doc_list", []))
            try:
                result = st.write_stream(gen)
                st.session_state.editor_content = result
                st.rerun()
            except Exception:
                st.error("เกิดข้อผิดพลาดในการเรียก AI — กรุณาลองใหม่อีกครั้ง")
```

### Pattern 3: Right-Click Bubble via declare_component

**What:** Use `st.components.v1.declare_component` to register a component with HTML/JS embedded as strings. The JS renders the textarea replacement, handles `contextmenu`, shows the bubble, and calls `Streamlit.setComponentValue({...})` to pass data back to Python.

**When to use:** Right-click bubble — the ONLY pattern that supports JS → Python data return in Streamlit.

**Critical mechanics (verified from Streamlit 1.55 source):**

1. `declare_component(name, path=None, url=None)` returns a callable `component_fn`.
2. When called with `component_fn(key=..., **kwargs)`, it renders the component and returns the value set by `Streamlit.setComponentValue(value)` from JS.
3. The component receives `kwargs` as `componentProps` in the JS frame.
4. The returned Python value is `None` until the JS calls `setComponentValue`.

**JS side pattern (inline HTML string):**
```javascript
// Inside the component's HTML:
// Streamlit.setComponentValue is available via the Streamlit JS API
// injected by the Streamlit host frame.
// Send data back: {selection_text, cursor_position, instruction, mode}
function submitBubble(mode, selectionText, cursorPos, instruction) {
    Streamlit.setComponentValue({
        mode: mode,
        selection_text: selectionText,
        cursor_position: cursorPos,
        instruction: instruction
    });
}
```

**Python side pattern:**
```python
# Source: st.components.v1 declare_component verified in Streamlit 1.55
import streamlit.components.v1 as stc

_editor_component = stc.declare_component(
    "right_click_editor",
    path=None,  # inline component — no separate frontend server
    url=None,
)
# NOTE: declare_component with path=None and url=None is NOT valid.
# For inline HTML, use the undocumented 'html' keyword OR use a temp directory.
# CORRECT approach: write component HTML to a temp dir and pass as path.
# See Pattern 3b below for the practical implementation.
```

**IMPORTANT FINDING:** `declare_component` requires either `path` (filesystem directory) or `url` (dev server URL). It cannot accept an inline HTML string directly. For a self-contained inline component without a separate frontend build, the practical approach is:

**Pattern 3b — Inline component via temp directory:**
```python
import os
import tempfile
import streamlit.components.v1 as stc

_COMPONENT_DIR = os.path.join(tempfile.gettempdir(), "wijaiwai_editor_component")
os.makedirs(_COMPONENT_DIR, exist_ok=True)
# Write index.html to the temp dir once at module load
_INDEX_HTML = """<!DOCTYPE html>..."""  # full JS + textarea HTML
with open(os.path.join(_COMPONENT_DIR, "index.html"), "w", encoding="utf-8") as f:
    f.write(_INDEX_HTML)

_right_click_editor = stc.declare_component("right_click_editor", path=_COMPONENT_DIR)
```

**Pattern 3c — Simpler alternative: st.components.v1.html() + hidden session state key:**

Since `st.components.v1.html()` renders in an iframe and cannot write directly to Python session state, a simpler approach (recommended for this phase) is to use a **hidden `st.text_input`** approach:

- The JS inside `html()` uses `window.parent.postMessage` to communicate with the parent frame.
- A separate Streamlit polling widget is NOT practical without third-party libs.

**FINAL RECOMMENDATION for right-click bubble:** Use `declare_component` with a temp directory for the component HTML/JS. This is the only reliable bidirectional JS→Python mechanism in Streamlit 1.55 without external packages.

**The component HTML receives `editor_content` as a prop, renders a full replacement textarea, intercepts `contextmenu`, shows the bubble, and on submit calls `Streamlit.setComponentValue({mode, selection_text, cursor_position, instruction})`.**

**Python reads the returned value each rerun, checks if it changed, calls `stream_answer()` with appropriate prompt, then writes back to `st.session_state.editor_content` and `st.rerun()`.**

### Pattern 4: Sarabun Font CSS Injection

**What:** Inject @import for Sarabun in st.markdown scoped to the textarea test ID.

**When to use:** Once in render_editor_panel(), after the panel header.

**Example:**
```python
# Source: existing Phase 2 font injection pattern in app.py
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Sarabun:wght@300;400;600&display=swap');
textarea[data-testid="stTextArea"],
div[data-testid="stTextArea"] textarea {
    font-family: 'Sarabun', sans-serif !important;
    font-size: 1rem;
    line-height: 1.7;
}
</style>
""", unsafe_allow_html=True)
```

### Anti-Patterns to Avoid

- **Writing to editor_content before stream completes:** Only assign `st.session_state.editor_content = result` after `st.write_stream()` returns. Never write partial tokens.
- **Using st.components.v1.html() for bidirectional data:** html() returns `DeltaGenerator`, not the JS value. It cannot return data from JS to Python.
- **Calling st.rerun() inside an except block after stream failure:** This would hide the error. Show `st.error()` and let the user re-trigger.
- **Re-initializing `st.tabs()` on every button click:** Tabs in Streamlit reset their active tab on rerun. Structure tabs at top-level of render_chat_panel() so the tab state persists.
- **Late import of declare_component:** Move the component declaration (file write + declare_component call) to module level or lazy-init with a guard (`if "_right_click_editor" not in st.session_state`).

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| AI text streaming | Custom token accumulator | `st.write_stream(gen)` | Already implemented in Phase 3; handles token buffering, exceptions, UI |
| RAG retrieval + generation | New OpenThaiGPT caller | `stream_answer(query, doc_list)` from rag.py | Fully implemented with think-tag parsing, error handling, citation extraction |
| Font injection | Custom font loader | `st.markdown(@import CSS)` | Established Phase 2 pattern; works in all Streamlit versions |
| Tab switching | Custom state flag + conditional rendering | `st.tabs()` | Native Streamlit widget; handles tab state, active tab UI |

**Key insight:** The entire AI service layer is complete from Phase 3. Phase 4 is purely UI — wiring buttons, tabs, and the JS component to existing services.

---

## Common Pitfalls

### Pitfall 1: declare_component Requires a Filesystem Path

**What goes wrong:** Calling `declare_component("name", path=None, url=None)` raises `StreamlitAPIException` — one of path or url must be provided.

**Why it happens:** Streamlit's component system requires either a local directory serving the component files or a dev server URL. There is no "inline HTML string" mode for `declare_component`.

**How to avoid:** Write the component HTML/JS to a temp directory at module init time. Use `tempfile.gettempdir()` + a fixed subdirectory name. Write `index.html` once with an `os.path.exists` guard to avoid repeated I/O.

**Warning signs:** `StreamlitAPIException: Must specify either 'path' or 'url'` on first render.

---

### Pitfall 2: Streamlit.setComponentValue Must Be Called After Streamlit.setFrameHeight

**What goes wrong:** The Streamlit JS API (`Streamlit.setComponentValue`, `Streamlit.setFrameHeight`) is injected into the iframe by the host frame. Calling `setComponentValue` before the Streamlit API is ready causes a `ReferenceError: Streamlit is not defined`.

**Why it happens:** The Streamlit API loads asynchronously. Components must wait for the `"streamlit:render"` event before interacting with the Streamlit API.

**How to avoid:**
```javascript
// Always wrap in the render event listener
window.addEventListener("message", function(event) {
    if (event.data.type === "streamlit:render") {
        // Now Streamlit API is ready
        Streamlit.setFrameHeight();
        // Set up contextmenu handlers here
    }
});
// Or use: document.addEventListener("DOMContentLoaded", ...)
// + check for Streamlit availability
```

**Warning signs:** Component renders blank or throws JS console errors on first load; works on subsequent reruns.

---

### Pitfall 3: st.tabs() Active Tab Resets on st.rerun()

**What goes wrong:** After an AI action button triggers `st.rerun()`, the active tab in `st.tabs()` resets to Tab 1 ("แชทถาม-ตอบ"), losing the user's Tab 2 selection.

**Why it happens:** `st.tabs()` without a `key` parameter does not persist active tab across reruns. The `default` parameter can specify the initially active tab but doesn't persist user selections without a key.

**Verified:** Streamlit 1.55 `st.tabs()` signature includes `key` and `default` parameters. Providing `key="chat_tabs"` persists the user's tab selection across reruns.

**How to avoid:**
```python
tab_chat, tab_custom = st.tabs(
    ["แชทถาม-ตอบ", "คำสั่งพิเศษ"],
    key="chat_mode_tabs"  # persists active tab across reruns
)
```

**Warning signs:** User switches to "คำสั่งพิเศษ" tab, submits instruction, `st.rerun()` fires, and user is bounced back to "แชทถาม-ตอบ" tab.

---

### Pitfall 4: Editor Content Key Conflict Between Component and st.text_area

**What goes wrong:** The right-click JS component renders a textarea as a visual replacement for `st.text_area`. If both `st.text_area(key="editor_content")` and the JS component are rendered simultaneously, they both try to own the editor content, causing sync conflicts and double-rendering.

**Why it happens:** Phase 4's CONTEXT.md decision is to use the JS component AS the editor textarea (not alongside it). However, the app.py stub currently has `st.text_area(..., key="editor_content")`. The plan must replace this stub — not render both.

**How to avoid:** In `render_editor_panel()`, render EITHER the native `st.text_area` (if no right-click bubble is needed on that rerun) OR the JS component (which contains the textarea). Since the JS component IS the textarea, remove the native `st.text_area` call and replace it entirely with the declare_component call.

The JS component receives `editor_content` as a prop, renders it in its own textarea, and on every keypress calls `Streamlit.setComponentValue({text: currentValue})` so Python stays in sync.

**Warning signs:** Two visible textarea boxes; content diverges between component and session state.

---

### Pitfall 5: Partial Write on Stream Error

**What goes wrong:** If `st.write_stream(gen)` raises an exception mid-stream, any partial content shown in the placeholder must NOT be committed to `st.session_state.editor_content`.

**Why it happens:** `st.write_stream()` renders tokens as they arrive. If the network fails halfway through, the rendered text is already visible but the Python variable `result` was never assigned.

**How to avoid:**
```python
result = None
try:
    result = st.write_stream(gen)
except Exception:
    st.error("เกิดข้อผิดพลาดในการเรียก AI — กรุณาลองใหม่อีกครั้ง")
# Only write to session state if we got a complete result
if result is not None:
    st.session_state.editor_content = result
    st.rerun()
```

**Warning signs:** Editor shows partial/truncated AI-generated text after a failed stream; content is corrupted.

---

## Code Examples

Verified patterns from existing codebase and Streamlit 1.55 internals:

### Sarabun CSS Injection
```python
# Source: Phase 2 app.py font injection pattern + CSS selector verification
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Sarabun:wght@300;400;600&display=swap');
div[data-testid="stTextArea"] textarea {
    font-family: 'Sarabun', sans-serif !important;
    font-size: 1rem;
    line-height: 1.8;
}
</style>
""", unsafe_allow_html=True)
```

### stream_answer() Reuse for Editor Actions
```python
# Source: backend/services/rag.py stream_answer() — Phase 3 implementation
# Signature: stream_answer(query: str, doc_list: list) -> tuple[generator, state_dict, citations_list]
# Editor action buttons call it exactly like chat does:
gen, state, _citations = stream_answer(
    f"สรุปข้อความต่อไปนี้ให้กระชับ:\n\n{editor_content}",
    st.session_state.get("doc_list", [])
)
result = st.write_stream(gen)  # returns str
```

### declare_component Initialization (module-level guard)
```python
# Source: Streamlit 1.55 components.v1.declare_component verified signature
import os, tempfile
import streamlit.components.v1 as stc

_COMPONENT_DIR = os.path.join(tempfile.gettempdir(), "wijaiwai_editor_v1")
_right_click_editor = None

def _get_editor_component():
    global _right_click_editor
    if _right_click_editor is None:
        os.makedirs(_COMPONENT_DIR, exist_ok=True)
        _write_component_html(_COMPONENT_DIR)  # write index.html once
        _right_click_editor = stc.declare_component(
            "right_click_editor", path=_COMPONENT_DIR
        )
    return _right_click_editor
```

### Component Value Reading Pattern
```python
# declare_component returns the value from Streamlit.setComponentValue(value)
# Returns None until the JS calls setComponentValue
component_fn = _get_editor_component()
bubble_result = component_fn(
    key="editor_component",
    editor_content=st.session_state.get("editor_content", ""),
    height=400,
)
# bubble_result is None on first render
# bubble_result is dict {mode, selection_text, cursor_position, instruction} after bubble submit
if bubble_result is not None and bubble_result.get("instruction"):
    _handle_bubble_submit(bubble_result)
```

### Custom Instruction System Prompt
```python
# For custom instruction tab — editing focused, not Q&A focused
CUSTOM_INSTRUCTION_SYSTEM = (
    "คุณเป็นผู้ช่วยแก้ไขงานวิจัยภาษาไทย ผู้ใช้จะส่งคำสั่งและเนื้อหาปัจจุบันมาให้ "
    "ให้แก้ไขหรือปรับปรุงเนื้อหาตามคำสั่ง ตอบเฉพาะเนื้อหาที่แก้ไขแล้วเท่านั้น "
    "รักษาสาระสำคัญและโครงสร้างเดิมเว้นแต่คำสั่งจะระบุให้เปลี่ยน"
)
# Passed as part of the query string to stream_answer() which assembles its own system prompt.
# The instruction + editor_content is sent as the query parameter:
query = f"[คำสั่ง]: {instruction}\n\n[เนื้อหาปัจจุบัน]:\n{editor_content}"
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Tiptap v3 rich-text editor (planned in STATE.md key decisions) | st.text_area() + JS declare_component | Architecture pivot to pure Python Streamlit | Custom component approach vs. full rich-text editor; simpler to maintain |
| FastAPI separate process | Direct Python import | 2026-03-24 (CLAUDE.md architecture change) | No HTTP layer; all logic in Streamlit |
| st.experimental_rerun() | st.rerun() | Streamlit ≥1.27 | experimental_rerun deprecated |

**Deprecated/outdated:**
- `st.experimental_rerun()`: Use `st.rerun()` in Streamlit 1.55. experimental_rerun is available but deprecated.
- `st.components.v1.declare_component` direct (without module import): The Streamlit 1.55 source shows the public surface is `from streamlit.components import v1; v1.declare_component(...)` — import the module, not the function directly to avoid deprecation warning.

---

## Open Questions

1. **Component rendering and st.text_area coexistence**
   - What we know: The CONTEXT.md decision says the JS component syncs bidirectionally with `st.session_state.editor_content`. The JS component renders its own textarea.
   - What's unclear: Whether to render a native `st.text_area` BELOW the JS component for accessibility fallback, or replace it entirely.
   - Recommendation: Replace entirely. Render ONLY the JS component in the editor area. The native `st.text_area` stub in app.py is removed when `render_editor_panel()` is called.

2. **Streamlit AppTest testability of declare_component**
   - What we know: The existing test suite uses AppTest (headless). AppTest does not execute JavaScript.
   - What's unclear: Whether the right-click bubble JS behavior can be covered by AppTest at all.
   - Recommendation: Test only Python-side logic (empty state guards, stream error handling, session state writes) with AppTest. Use Playwright for the JS bubble interaction (existing Playwright setup in tests/ supports this). JS component tests are manual-only in the Wave 0 gap list.

3. **Component state persistence across reruns with key="editor_component"**
   - What we know: `declare_component` with a fixed key preserves value across reruns until the JS calls `setComponentValue` with a new value.
   - What's unclear: Whether the component value resets when `st.rerun()` is triggered by a button action.
   - Recommendation: After processing a bubble_result, clear it by calling `setComponentValue(null)` from JS, or use a Streamlit session state flag to mark the result as "consumed" so it isn't re-processed on subsequent reruns.

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| streamlit | UI framework | YES | 1.55.0 | — |
| streamlit.components.v1 | Right-click bubble | YES | (bundled 1.55) | — |
| Google Fonts CDN (Sarabun) | REQ-027 editor font | Requires internet | — | Use system sans-serif as fallback in CSS |
| pytest | Testing | YES | (in requirements.txt) | — |
| playwright | Bubble JS tests | YES | (in requirements.txt) | Skip JS tests, use manual verification |
| backend/services/rag.py | AI actions (REQ-031) | YES | Phase 3 complete | — |
| tempfile module | declare_component path | YES | (Python stdlib) | — |

**Missing dependencies with no fallback:** None.

**Missing dependencies with fallback:**
- Google Fonts CDN (Sarabun): Add `font-family: 'Sarabun', 'Prompt', sans-serif` — Prompt is already loaded; degrades gracefully on offline VPS.

---

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 9.0+ (installed) + Streamlit AppTest |
| Config file | none — pytest uses default discovery |
| Quick run command | `pytest tests/test_editor_panel.py -v` |
| Full suite command | `pytest tests/ -v` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| REQ-026 | editor_content session state initialized | unit (AppTest) | `pytest tests/test_editor_panel.py::TestEditorInit -x` | ❌ Wave 0 |
| REQ-027 | Sarabun CSS injected in rendered HTML | smoke (AppTest) | `pytest tests/test_editor_panel.py::TestEditorFont -x` | ❌ Wave 0 |
| REQ-028 | Action buttons present in rendered layout | unit (AppTest) | `pytest tests/test_editor_panel.py::TestEditorButtons -x` | ❌ Wave 0 |
| REQ-029 | Stream result replaces editor_content after button | unit (AppTest) | `pytest tests/test_editor_panel.py::TestEditorAIAction -x` | ❌ Wave 0 |
| REQ-030 | Custom instruction tab present; empty guard fires | unit (AppTest) | `pytest tests/test_editor_panel.py::TestCustomInstruction -x` | ❌ Wave 0 |
| REQ-031 | stream_answer called with editor content as query | unit (AppTest mock) | `pytest tests/test_editor_panel.py::TestEditorRAG -x` | ❌ Wave 0 |

### Sampling Rate
- **Per task commit:** `pytest tests/test_editor_panel.py -v`
- **Per wave merge:** `pytest tests/ -v`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `tests/test_editor_panel.py` — covers REQ-026 through REQ-031
- [ ] `conftest.py` update — add `make_stream_answer` mock patches for editor panel (already exists for chat; reuse pattern)

*(conftest.py already exists with AppTest helpers and all_mocks context manager — reuse without modification)*

---

## Project Constraints (from CLAUDE.md)

| Directive | Applies To |
|-----------|-----------|
| No OpenAI SDK — use `requests` sync, "apikey" header | All AI calls in Phase 4 (action buttons, custom instruction) |
| No local embedding models | RAG calls use Pinecone Inference API via existing stream_answer() |
| st.text_area() for editor — LOCKED | REQ-026; no rich-text/Tiptap replacement |
| Pure Python only — no JavaScript frontend | Right-click bubble MUST be implemented via st.components.v1 declare_component embedded in Python |
| No separate FastAPI process | All logic stays in Streamlit Python imports |
| context-hub-knowledge/docs first before website | No Streamlit-specific doc in context-hub-knowledge; research used installed Streamlit source directly |
| OpenThaiGPT rate limits: 5 req/s, 200 req/min | Applies to action button calls; do not add debounce loops but do not trigger multiple buttons simultaneously |
| `sys.path.insert(0, "backend/")` in app.py | editor_panel.py uses `from services.rag import stream_answer` (late import inside render function) |
| Late imports inside render functions | render_editor_panel() imports stream_answer at call time, not at module load |

---

## Sources

### Primary (HIGH confidence)
- Installed Streamlit 1.55.0 source at `venv/Lib/site-packages/streamlit/` — `st.tabs()` signature, `st.components.v1.html()` signature, `declare_component` signature, `_bidi_component` availability
- `backend/services/rag.py` (Phase 3, exists) — stream_answer() API, return signature
- `components/chat_panel.py` (Phase 3, exists) — st.write_stream pattern, session state write pattern
- `app.py` (exists) — stub code being replaced, col_editor definition
- `tests/conftest.py` (exists) — AppTest fixture patterns, all_mocks usage

### Secondary (MEDIUM confidence)
- `venv/Lib/site-packages/streamlit/components/v2/bidi_component/main.py` — verified `_bidi_component` is internal undocumented API; not for public use
- `venv/Lib/site-packages/streamlit/components/v1/components.py` — `declare_component` requires path or url (verified from source)

### Tertiary (LOW confidence)
- None — all findings verified from installed source code

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — verified from installed Streamlit 1.55 source and Phase 3 existing code
- Architecture: HIGH — patterns derived from working Phase 3 code; custom component approach verified from Streamlit internals
- Pitfalls: HIGH — derived from reading actual component system source code, not documentation assumptions

**Research date:** 2026-03-24
**Valid until:** 2026-04-24 (Streamlit 1.55 stable; no fast-moving dependencies)
