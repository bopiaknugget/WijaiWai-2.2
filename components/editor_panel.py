"""
Editor workspace panel (center column) for Wijaiwai.

Renders the text editor with Sarabun font injection and a right-click context-menu bubble via declare_component:
- Right-click on selected text -> edit bubble ("ต้องการแก้ไข content นี้อย่างไร?")
- Right-click on empty area -> append bubble ("ต้องการเพิ่ม content อะไร?")

Follows the same late-import pattern as chat_panel.py to avoid Pinecone SDK
initialization at module load time.
"""
import os
import tempfile
import streamlit as st
import streamlit.components.v1 as stc

# ── Component temp dir (written once per process) ─────────────────────────────
_COMPONENT_DIR = os.path.join(tempfile.gettempdir(), "wijaiwai_editor_v1")
_right_click_editor = None

_INDEX_HTML = """\
<!DOCTYPE html>
<html lang="th">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }

  body {
    font-family: 'Prompt', sans-serif;
    background: transparent;
    overflow: hidden;
  }

  @import url('https://fonts.googleapis.com/css2?family=Prompt:wght@300;400;600&display=swap');

  #editor-wrap {
    width: 100%;
    height: 100%;
  }

  #editor {
    width: 100%;
    height: 100%;
    min-height: 380px;
    padding: 0.75rem;
    font-family: 'Prompt', sans-serif;
    font-size: 1rem;
    line-height: 1.8;
    border: 1px solid #d1d5db;
    border-radius: 0.375rem;
    resize: none;
    outline: none;
    color: #1f2937;
    background: #ffffff;
    transition: border-color 0.15s ease;
  }

  #editor:focus {
    border-color: #6366f1;
    box-shadow: 0 0 0 2px rgba(99, 102, 241, 0.15);
  }

  /* Floating bubble */
  #bubble {
    display: none;
    position: fixed;
    z-index: 9999;
    background: #ffffff;
    border: 1px solid #d1d5db;
    border-radius: 0.5rem;
    box-shadow: 0 4px 16px rgba(0,0,0,0.15);
    padding: 0.75rem;
    min-width: 240px;
    max-width: 320px;
  }

  #bubble-label {
    font-size: 0.85rem;
    color: #374151;
    font-weight: 600;
    margin-bottom: 0.5rem;
    font-family: 'Prompt', sans-serif;
  }

  #bubble-input {
    width: 100%;
    padding: 0.4rem 0.6rem;
    font-size: 0.9rem;
    font-family: 'Prompt', sans-serif;
    border: 1px solid #d1d5db;
    border-radius: 0.375rem;
    outline: none;
    margin-bottom: 0.5rem;
    color: #1f2937;
  }

  #bubble-input:focus {
    border-color: #6366f1;
  }

  #bubble-confirm {
    display: inline-block;
    padding: 0.35rem 1rem;
    background: #6366f1;
    color: #ffffff;
    border: none;
    border-radius: 0.375rem;
    font-size: 0.85rem;
    font-family: 'Prompt', sans-serif;
    cursor: pointer;
    transition: background 0.15s ease;
  }

  #bubble-confirm:hover {
    background: #4f46e5;
  }

  #bubble-cancel {
    display: inline-block;
    padding: 0.35rem 0.75rem;
    background: transparent;
    color: #6b7280;
    border: 1px solid #d1d5db;
    border-radius: 0.375rem;
    font-size: 0.85rem;
    font-family: 'Prompt', sans-serif;
    cursor: pointer;
    margin-left: 0.4rem;
    transition: background 0.15s ease;
  }

  #bubble-cancel:hover {
    background: #f3f4f6;
  }
</style>
</head>
<body>

<div id="editor-wrap">
  <textarea id="editor" placeholder="เริ่มเขียนที่นี่..."></textarea>
</div>

<div id="bubble">
  <div id="bubble-label">ต้องการแก้ไข content นี้อย่างไร?</div>
  <input id="bubble-input" type="text" placeholder="พิมพ์คำสั่ง..." autocomplete="off" />
  <div style="margin-top:0.25rem;">
    <button id="bubble-confirm">ยืนยัน</button>
    <button id="bubble-cancel">ยกเลิก</button>
  </div>
</div>

<script>
(function() {
  // ── State ───────────────────────────────────────────────────────────────────
  var editor = document.getElementById('editor');
  var bubble = document.getElementById('bubble');
  var bubbleLabel = document.getElementById('bubble-label');
  var bubbleInput = document.getElementById('bubble-input');
  var bubbleConfirm = document.getElementById('bubble-confirm');
  var bubbleCancel = document.getElementById('bubble-cancel');

  var _currentMode = 'append';
  var _currentSelection = '';
  var _currentCursor = 0;
  var _syncing = false;  // Guard against echo-sync loops
  var _lastSentText = null;
  var _cmdId = 0;          // Incremented per bubble confirm — used for deduplication on Python side
  var _lastAppliedEpoch = 0; // Tracks the last write_epoch applied from Python

  // ── Streamlit communication helpers ────────────────────────────────────────
  function sendToStreamlit(type, data) {
    var msg = Object.assign({ isStreamlitMessage: true, type: type }, data);
    window.parent.postMessage(msg, '*');
  }

  function setComponentValue(value) {
    sendToStreamlit('streamlit:setComponentValue', { value: value });
  }

  function setFrameHeight(height) {
    sendToStreamlit('streamlit:setFrameHeight', { height: height || document.body.scrollHeight });
  }

  // ── Frame height ────────────────────────────────────────────────────────────
  function updateHeight() {
    setFrameHeight(document.getElementById('editor-wrap').offsetHeight + 8);
  }

  // ── Bubble utilities ─────────────────────────────────────────────────────────
  function showBubble(x, y, mode) {
    _currentMode = mode;
    bubbleLabel.textContent = (mode === 'edit')
      ? 'ต้องการแก้ไข content นี้อย่างไร?'
      : 'ต้องการเพิ่ม content อะไร?';
    bubbleInput.value = '';
    bubble.style.display = 'block';

    // Position: try to keep inside viewport
    var bw = 320, bh = 100;
    var vw = window.innerWidth, vh = window.innerHeight;
    var left = Math.min(x, vw - bw - 8);
    var top  = Math.min(y, vh - bh - 8);
    if (left < 4) left = 4;
    if (top  < 4) top  = 4;
    bubble.style.left = left + 'px';
    bubble.style.top  = top  + 'px';

    setTimeout(function() { bubbleInput.focus(); }, 50);
  }

  function hideBubble() {
    bubble.style.display = 'none';
    bubbleInput.value = '';
  }

  // ── Editor sync (text -> Python) ─────────────────────────────────────────────
  function syncText() {
    var text = editor.value;
    if (text === _lastSentText) return;
    _lastSentText = text;
    setComponentValue({ type: 'sync', text: text });
  }

  // ── Events ───────────────────────────────────────────────────────────────────
  // Input: sync to Python on each keystroke (throttled on Python side)
  editor.addEventListener('input', function() {
    syncText();
    updateHeight();
  });

  // Right-click on textarea
  editor.addEventListener('contextmenu', function(e) {
    e.preventDefault();
    e.stopPropagation();

    var start = editor.selectionStart;
    var end   = editor.selectionEnd;
    var mode  = (start !== end) ? 'edit' : 'append';

    _currentSelection = editor.value.substring(start, end);
    _currentCursor    = start;

    showBubble(e.clientX, e.clientY, mode);
  });

  // Confirm bubble
  bubbleConfirm.addEventListener('click', function() {
    var instruction = bubbleInput.value.trim();
    if (!instruction) {
      hideBubble();
      return;
    }
    _cmdId += 1;
    setComponentValue({
      type: 'bubble',
      cmd_id: _cmdId,
      mode: _currentMode,
      selection_text: _currentSelection,
      cursor_position: _currentCursor,
      instruction: instruction
    });
    hideBubble();
  });

  // Cancel bubble
  bubbleCancel.addEventListener('click', function() {
    hideBubble();
  });

  // Escape key dismisses bubble
  document.addEventListener('keydown', function(e) {
    if (e.key === 'Escape') {
      hideBubble();
    }
    // Enter in bubble input confirms
    if (e.key === 'Enter' && bubble.style.display !== 'none' && document.activeElement === bubbleInput) {
      e.preventDefault();
      bubbleConfirm.click();
    }
  });

  // Click outside bubble dismisses it
  document.addEventListener('mousedown', function(e) {
    if (bubble.style.display !== 'none' && !bubble.contains(e.target) && e.target !== editor) {
      hideBubble();
    }
  });

  // ── Streamlit render event (receives props) ──────────────────────────────────
  window.addEventListener('message', function(event) {
    var data = event.data;
    if (!data) return;

    if (data.type === 'streamlit:render') {
      // Streamlit host sends render events — data.args is a flat props object (no kwargs nesting)
      var props = data.args || {};

      // Only update the editor when Python explicitly increments write_epoch.
      // Normal sync echoes from Streamlit never change the epoch, so they are ignored.
      // This prevents mid-typing overwrites caused by stale re-renders.
      var epoch = props.write_epoch || 0;
      var incoming = (props.editor_content !== undefined && props.editor_content !== null)
        ? String(props.editor_content) : '';

      if (epoch > _lastAppliedEpoch) {
        _lastAppliedEpoch = epoch;
        editor.value = incoming;
        _lastSentText = incoming;
        // Highlight the newly inserted AI text if positions were provided
        var ss = (props.select_start !== undefined && props.select_start >= 0) ? props.select_start : 0;
        var se = (props.select_end   !== undefined && props.select_end   >= 0) ? props.select_end   : incoming.length;
        editor.focus();
        editor.setSelectionRange(ss, Math.min(se, incoming.length));
      }

      // Apply height from props
      if (props.height) {
        editor.style.minHeight = props.height + 'px';
      }

      setFrameHeight((props.height || 400) + 8);
      return;
    }
  });

  // ── Initial height signal ────────────────────────────────────────────────────
  setFrameHeight(408);

  // ── Component ready handshake (required by Streamlit protocol) ───────────────
  // Must be sent AFTER setFrameHeight so the host processes them in order.
  sendToStreamlit('streamlit:componentReady', { apiVersion: 1 });

})();
</script>
</body>
</html>
"""


def _get_editor_component():
    """Lazy-init the declare_component, writing index.html to a temp dir once."""
    global _right_click_editor
    if _right_click_editor is None:
        os.makedirs(_COMPONENT_DIR, exist_ok=True)
        index_path = os.path.join(_COMPONENT_DIR, "index.html")
        # Always rewrite on startup so code changes take effect
        with open(index_path, "w", encoding="utf-8") as fh:
            fh.write(_INDEX_HTML)
        _right_click_editor = stc.declare_component("right_click_editor", path=_COMPONENT_DIR)
    return _right_click_editor


def _handle_bubble_submit(result: dict) -> None:
    """Process a right-click bubble submission: call AI and show result below the editor.

    The AI result is stored in st.session_state["editor_ai_result"] and rendered in a
    dedicated container below the editor buttons — it does NOT modify editor_content.
    """
    from services.rag import stream_answer

    mode = result.get("mode", "")
    selection_text = result.get("selection_text", "")
    instruction = result.get("instruction", "").strip()

    if not instruction:
        return  # Empty bubble input — dismiss without AI call

    doc_list = st.session_state.get("doc_list", [])

    if mode == "edit" and selection_text:
        query = (
            f"แก้ไขข้อความต่อไปนี้ตามคำสั่ง: {instruction}\n\n"
            f"ข้อความที่เลือก:\n{selection_text}"
        )
    else:
        query = f"เขียนเนื้อหาตามคำสั่ง: {instruction}"

    gen, _state, _citations = stream_answer(query, doc_list)
    result_text = None
    try:
        result_text = st.write_stream(gen)
    except Exception:
        st.error("เกิดข้อผิดพลาดในการเรียก AI — กรุณาลองใหม่อีกครั้ง")

    if result_text is not None:
        # Store result for display below the editor — do NOT touch editor_content here.
        st.session_state["editor_ai_result"] = {
            "text": result_text,
            "mode": mode,
            "selection": selection_text,
            "cursor_position": result.get("cursor_position", 0),
            "instruction": instruction,
        }
        st.rerun()


def render_editor_panel():
    """Render the editor workspace (center column) with JS textarea and Sarabun font."""
    # --- Prompt font enforcement for editor panel (REQ-027) ---
    # Reinforces the global Prompt font on the text area widget to override any browser defaults.
    st.markdown("""
    <style>
    div[data-testid="stTextArea"] textarea {
        font-family: 'Prompt', sans-serif !important;
        font-size: 1rem;
        line-height: 1.8;
    }
    </style>
    """, unsafe_allow_html=True)

    # --- Header ---
    st.markdown(
        '<p style="font-size:1.33rem;font-weight:700;font-family:Montserrat,Prompt,sans-serif;'
        'margin-bottom:0.3rem;">Research Workspace</p>',
        unsafe_allow_html=True,
    )

    # --- Title input ---
    if "editor_title" not in st.session_state:
        st.session_state.editor_title = ""
    st.text_input("ชื่อเรื่อง", key="editor_title", placeholder="ใส่ชื่อเรื่องของงานวิจัย...")

    # --- Editor via JS component (REQ-026 + right-click bubble REQ-028/REQ-029) ---
    # If an AI action wrote a pending result, apply it BEFORE the widget is instantiated
    # (Streamlit forbids writing a widget-bound key after the widget renders)
    if "_editor_pending" in st.session_state:
        st.session_state.editor_content = st.session_state.pop("_editor_pending")
    if "editor_content" not in st.session_state:
        st.session_state.editor_content = ""
    if "_editor_write_epoch" not in st.session_state:
        st.session_state["_editor_write_epoch"] = 0

    component_fn = _get_editor_component()
    component_result = component_fn(
        key="editor_component",
        editor_content=st.session_state.get("editor_content", ""),
        write_epoch=st.session_state.get("_editor_write_epoch", 0),
        select_start=st.session_state.get("_editor_select_start", -1),
        select_end=st.session_state.get("_editor_select_end", -1),
        height=400,
        default=None,
    )

    # Process component result
    if component_result is not None and isinstance(component_result, dict):
        result_type = component_result.get("type")

        if result_type == "sync":
            # Bidirectional sync: JS textarea text changed.
            # _inhibit_sync is set when Python just wrote a pending edit — skip the
            # stale JS echo that would otherwise overwrite the new content.
            if st.session_state.pop("_inhibit_sync", False):
                pass  # stale sync from before the pending write — discard
            else:
                new_text = component_result.get("text", "")
                if new_text != st.session_state.get("editor_content", ""):
                    st.session_state.editor_content = new_text

        elif result_type == "bubble":
            # Right-click bubble submitted — deduplication guard prevents re-firing on
            # every Streamlit rerun (custom components re-send their last value each run).
            incoming_cmd_id = component_result.get("cmd_id")
            last_cmd_id = st.session_state.get("_last_bubble_id")
            if incoming_cmd_id is not None and incoming_cmd_id == last_cmd_id:
                pass  # Already processed this command — skip
            else:
                st.session_state["_last_bubble_id"] = incoming_cmd_id
                _handle_bubble_submit(component_result)

    # --- AI Result Panel (right-click bubble output) ---
    # Displayed BELOW the editor and action buttons; does not modify editor_content.
    ai_result = st.session_state.get("editor_ai_result")
    if ai_result:
        st.divider()
        st.markdown(
            '<p style="font-size:0.95rem;font-weight:700;font-family:Prompt,sans-serif;'
            'margin-bottom:0.4rem;">ผลลัพธ์จาก AI</p>',
            unsafe_allow_html=True,
        )
        mode_label = "แก้ไข" if ai_result.get("mode") == "edit" else "เพิ่มเนื้อหา"
        instruction_display = ai_result.get("instruction", "")
        st.caption(f"คำสั่ง ({mode_label}): {instruction_display}")
        with st.container(border=True):
            st.markdown(ai_result["text"])
        result_col1, result_col2 = st.columns([1, 4])
        with result_col1:
            if st.button("ยืนยันการแก้ไข", key="btn_confirm_ai_result", use_container_width=True):
                # Replace selected text using cursor position for precise slicing
                current = st.session_state.get("editor_content", "")
                selection = ai_result.get("selection", "")
                start = ai_result.get("cursor_position", 0)
                end = start + len(selection)
                result_text = ai_result["text"]
                if selection and 0 <= start <= end <= len(current) and current[start:end] == selection:
                    # Position-based replace — most reliable
                    new_content = current[:start] + result_text + current[end:]
                    sel_start, sel_end = start, start + len(result_text)
                elif selection and selection in current:
                    # Fallback: text-match replace
                    idx = current.index(selection)
                    new_content = current.replace(selection, result_text, 1)
                    sel_start, sel_end = idx, idx + len(result_text)
                else:
                    # Append fallback
                    sep = "\n\n" if current.strip() else ""
                    new_content = current + sep + result_text
                    sel_start = len(current) + len(sep)
                    sel_end = sel_start + len(result_text)
                st.session_state["_editor_pending"] = new_content
                st.session_state["_editor_select_start"] = sel_start
                st.session_state["_editor_select_end"] = sel_end
                st.session_state["_inhibit_sync"] = True
                st.session_state["_editor_write_epoch"] = st.session_state.get("_editor_write_epoch", 0) + 1
                st.session_state.pop("editor_ai_result", None)
                st.rerun()
        with result_col2:
            if st.button("ล้างผลลัพธ์", key="btn_clear_ai_result", use_container_width=True):
                st.session_state.pop("editor_ai_result", None)
                st.rerun()

    # --- Custom Instruction Result Panel (from คำสั่งพิเศษ tab in chat panel) ---
    # Displayed BELOW the editor; requires explicit confirmation before modifying editor_content.
    custom_result = st.session_state.get("custom_instruction_ai_result")
    if custom_result:
        st.divider()
        st.markdown(
            '<p style="font-size:0.95rem;font-weight:700;font-family:Prompt,sans-serif;'
            'margin-bottom:0.4rem;">ผลลัพธ์จากแก้ไขโครงสร้างงานวิจัย</p>',
            unsafe_allow_html=True,
        )
        instr_display = custom_result.get("instruction", "")
        st.caption(f"คำสั่ง: {instr_display}")
        # Warning: clearly describe what confirmation will do
        original = custom_result.get("original_content", "")
        original_preview = (original[:120] + "...") if len(original) > 120 else original
        st.warning(
            f"การยืนยันจะ **แทนที่เนื้อหาทั้งหมด** ในตัวแก้ไขด้วยผลลัพธ์ด้านล่าง\n\n"
            f"เนื้อหาเดิม ({len(original)} ตัวอักษร): _{original_preview}_",
        )
        with st.container(border=True):
            st.markdown(custom_result["text"])
        custom_col1, custom_col2 = st.columns([1, 4])
        with custom_col1:
            if st.button("ยืนยันการแก้ไข", key="btn_confirm_custom_result", use_container_width=True):
                result_text = custom_result["text"]
                st.session_state["_editor_pending"] = result_text
                st.session_state["_editor_select_start"] = 0
                st.session_state["_editor_select_end"] = len(result_text)
                st.session_state["_inhibit_sync"] = True
                st.session_state["_editor_write_epoch"] = st.session_state.get("_editor_write_epoch", 0) + 1
                st.session_state.pop("custom_instruction_ai_result", None)
                st.rerun()
        with custom_col2:
            if st.button("ยกเลิก", key="btn_cancel_custom_result", use_container_width=True):
                st.session_state.pop("custom_instruction_ai_result", None)
                st.rerun()
