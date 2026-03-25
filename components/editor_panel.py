"""
Editor workspace panel (center column) for Wijaiwai.

Renders the text editor with Sarabun font injection and a right-click context-menu bubble via declare_component:
- Right-click on selected text -> edit bubble ("ต้องการแก้ไข content นี้อย่างไร?")
- Right-click on empty area -> append bubble ("ต้องการเพิ่ม content อะไร?")

Follows the same late-import pattern as chat_panel.py to avoid Pinecone SDK
initialization at module load time.

Phase 07-01: Document toolbar (Import / Export / Save / Load) added above the title.
Phase 08-01: Research template tab added (บทคัดย่อ + บทที่ 1–5 generation via stream_answer).
Phase 09-01: Expert review button (ตรวจงาน) + revision button (แก้ไขตามคำแนะนำ).
Phase 10-01: Auto citation button (อ้างอิงอัตโนมัติ) — APA7 in-text citations + reference list.
"""
import io
import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as stc

# ── Saves directory ────────────────────────────────────────────────────────────
_SAVES_DIR = Path(__file__).parent.parent / "saves"

# ── Research template definitions (Phase 08-01) ────────────────────────────────
TEMPLATE_OPTIONS = {
    "บทคัดย่อ (Abstract)": "abstract",
    "บทที่ 1 — บทนำ": "chapter_1",
    "บทที่ 2 — เอกสารและงานวิจัยที่เกี่ยวข้อง": "chapter_2",
    "บทที่ 3 — วิธีดำเนินการวิจัย": "chapter_3",
    "บทที่ 4 — ผลการวิจัย": "chapter_4",
    "บทที่ 5 — สรุปผล อภิปราย และข้อเสนอแนะ": "chapter_5",
}

TEMPLATE_PROMPTS = {
    "abstract": (
        "เขียนบทคัดย่อ (Abstract) ภาษาไทยสำหรับงานวิจัย โดยครอบคลุม: "
        "ความเป็นมาและความสำคัญของปัญหา, วัตถุประสงค์, วิธีดำเนินการวิจัย, "
        "ผลการวิจัย และข้อสรุป ความยาวประมาณ 200–300 คำ"
    ),
    "chapter_1": (
        "เขียนบทที่ 1 (บทนำ) ของงานวิจัยภาษาไทย ประกอบด้วย: "
        "ความเป็นมาและความสำคัญของปัญหา, วัตถุประสงค์ของการวิจัย, "
        "ขอบเขตของการวิจัย, นิยามศัพท์เฉพาะ และประโยชน์ที่คาดว่าจะได้รับ"
    ),
    "chapter_2": (
        "เขียนบทที่ 2 (เอกสารและงานวิจัยที่เกี่ยวข้อง) ภาษาไทย โดยสรุปแนวคิด ทฤษฎี "
        "และงานวิจัยที่เกี่ยวข้องที่ค้นพบจากเอกสารที่มีอยู่"
    ),
    "chapter_3": (
        "เขียนบทที่ 3 (วิธีดำเนินการวิจัย) ภาษาไทย ประกอบด้วย: "
        "รูปแบบการวิจัย, ประชากรและกลุ่มตัวอย่าง, เครื่องมือที่ใช้ในการวิจัย, "
        "การเก็บรวบรวมข้อมูล และการวิเคราะห์ข้อมูล"
    ),
    "chapter_4": (
        "เขียนบทที่ 4 (ผลการวิจัย) ภาษาไทย นำเสนอผลการวิเคราะห์ข้อมูล "
        "ตามวัตถุประสงค์ของการวิจัยอย่างเป็นระบบ"
    ),
    "chapter_5": (
        "เขียนบทที่ 5 (สรุปผล อภิปรายผล และข้อเสนอแนะ) ภาษาไทย ประกอบด้วย: "
        "สรุปผลการวิจัย, อภิปรายผล, ข้อเสนอแนะ และข้อเสนอแนะสำหรับการวิจัยครั้งต่อไป"
    ),
}


# ── Expert review prompt (Phase 09-01) ────────────────────────────────────────
REVIEW_SYSTEM = """คุณคือผู้เชี่ยวชาญด้านการวิจัยทางวิชาการ ประเมินเนื้อหาที่ได้รับในฐานะกรรมการตรวจงานวิจัย

ให้ผลลัพธ์ในรูปแบบนี้เท่านั้น — ห้ามเพิ่มหัวข้ออื่น:

**คะแนนรวม:** X/10

**จุดเด่น (สีเขียว):**
- [ระบุส่วนหรือประโยคที่ดี พร้อมเหตุผลสั้นๆ]

**จุดที่ควรปรับปรุง (สีแดง):**
- [ระบุส่วนหรือประโยคที่ควรแก้ไข พร้อมเหตุผลและข้อเสนอแนะ]

**ข้อเสนอแนะโดยรวม:**
[สรุป 2–3 ประโยค ไม่ยาวเกินไป]

ใช้ภาษาไทยที่ชัดเจน ตรงประเด็น ไม่เยิ่นเย้อ"""


def _render_review_html(text: str) -> str:
    """Wrap review section headers with color highlights for readability."""
    lines = text.split("\n")
    out = []
    mode = None
    for line in lines:
        if "จุดเด่น" in line or "สีเขียว" in line:
            mode = "green"
            out.append(f'<span style="color:#16a34a;font-weight:600">{line}</span>')
        elif "จุดที่ควรปรับปรุง" in line or "สีแดง" in line:
            mode = "red"
            out.append(f'<span style="color:#dc2626;font-weight:600">{line}</span>')
        elif line.startswith("- ") and mode == "green":
            out.append(f'<span style="color:#15803d">{line}</span>')
        elif line.startswith("- ") and mode == "red":
            out.append(f'<span style="color:#b91c1c">{line}</span>')
        else:
            if "คะแนนรวม" in line or "ข้อเสนอแนะโดยรวม" in line:
                mode = None
            out.append(line)
    return "\n".join(out)


# ── Auto-citation (Phase 10-01) ────────────────────────────────────────────────

MAX_CONTENT_CHARS = 3000

CITATION_PROMPT_TEMPLATE = """คุณคือผู้ช่วยนักวิจัยที่เชี่ยวชาญด้านการอ้างอิงแบบ APA7

งานของคุณ:
1. อ่านเนื้อหางานวิจัยและรายชื่อเอกสารในฐานความรู้
2. เพิ่มการอ้างอิงในวงเล็บ [ชื่อเอกสาร] ต่อท้ายประโยคหรือย่อหน้าที่เนื้อหาเกี่ยวข้องกับเอกสารนั้น
3. สร้างรายการอ้างอิง (References) ท้ายเนื้อหาในรูปแบบ APA7

กฎสำคัญ:
- อ้างอิงเฉพาะเอกสารที่มีในรายการด้านล่าง ห้ามสร้างแหล่งอ้างอิงขึ้นเอง
- ใส่ [ชื่อเอกสาร] เฉพาะที่เนื้อหาเกี่ยวข้องจริง ไม่ต้องใส่ทุกประโยค
- รูปแบบการอ้างอิงในเนื้อหา: (ชื่อเอกสาร, n.d.) หรือ (ชื่อเอกสาร)
- รายการอ้างอิงท้ายเนื้อหา: ใช้รูปแบบ APA7 โดยใช้ชื่อเอกสารเป็น Title ของแหล่งอ้างอิง

เอกสารในฐานความรู้:
{doc_context}

เนื้อหาที่ต้องการเพิ่มการอ้างอิง:
{content}

ให้ผลลัพธ์เป็นเนื้อหาที่มีการอ้างอิงครบถ้วนพร้อมรายการอ้างอิงท้าย ไม่ต้องอธิบายเพิ่มเติม"""


def _build_doc_context(doc_list: list) -> str:
    """Return a numbered list of documents with title and summary for the citation prompt."""
    if not doc_list:
        return "ไม่มีเอกสารในฐานความรู้"
    lines = []
    for i, doc in enumerate(doc_list, 1):
        title = doc.get("title", "ไม่ทราบชื่อ")
        source_type = doc.get("source_type", "")
        summary = doc.get("summary", "")[:200]  # keep prompt size manageable
        lines.append(f"{i}. [{title}] ({source_type}) — {summary}")
    return "\n".join(lines)


def _ensure_saves_dir() -> None:
    _SAVES_DIR.mkdir(exist_ok=True)


def _slug(text: str) -> str:
    """Create a filesystem-safe slug from a title string."""
    slug = re.sub(r"[^\w\u0E00-\u0E7F\s-]", "", text).strip()
    slug = re.sub(r"[\s]+", "_", slug)
    return slug or "untitled"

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


def _toolbar_import() -> None:
    """Render import file uploader panel and process uploaded file into editor."""
    st.markdown(
        '<p style="font-size:0.9rem;font-weight:600;font-family:Prompt,sans-serif;'
        'margin-bottom:0.2rem;">นำเข้าไฟล์เข้าตัวแก้ไข</p>',
        unsafe_allow_html=True,
    )
    uploaded = st.file_uploader(
        "เลือกไฟล์เพื่อนำเข้า (DOCX, PDF, TXT)",
        type=["docx", "pdf", "txt"],
        key="toolbar_import_file",
    )
    if uploaded is not None:
        file_bytes = uploaded.read()
        ext = uploaded.name.rsplit(".", 1)[-1].lower()
        extracted = ""
        try:
            if ext == "txt":
                extracted = file_bytes.decode("utf-8", errors="replace")
            elif ext == "docx":
                import docx as python_docx  # python-docx
                doc = python_docx.Document(io.BytesIO(file_bytes))
                extracted = "\n".join(p.text for p in doc.paragraphs)
            elif ext == "pdf":
                from pdfminer.high_level import extract_text as pdfminer_extract
                extracted = pdfminer_extract(io.BytesIO(file_bytes)) or ""
        except Exception as exc:
            st.error(f"ไม่สามารถอ่านไฟล์ได้: {exc}")
            return

        # Push into editor via staging-key pattern
        st.session_state["_editor_pending"] = extracted
        st.session_state["_editor_write_epoch"] = (
            st.session_state.get("_editor_write_epoch", 0) + 1
        )
        st.session_state["_inhibit_sync"] = True
        # Set title from filename (strip extension)
        st.session_state.editor_title = uploaded.name.rsplit(".", 1)[0]
        # Clear toolbar mode
        st.session_state["_toolbar_mode"] = None
        st.success(f"นำเข้า '{uploaded.name}' สำเร็จแล้ว")
        st.rerun()

    col_cancel, _ = st.columns([1, 4])
    with col_cancel:
        if st.button("ยกเลิก", key="btn_import_cancel", use_container_width=True):
            st.session_state["_toolbar_mode"] = None
            st.rerun()


def _toolbar_export() -> None:
    """Build a DOCX in memory and show a download button for the current editor content."""
    import docx as python_docx  # python-docx

    title = st.session_state.get("editor_title", "") or "document"
    content = st.session_state.get("editor_content", "")

    doc = python_docx.Document()
    if title:
        doc.add_heading(title, level=1)
    for line in content.split("\n"):
        doc.add_paragraph(line)

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)

    safe_title = _slug(title) or "document"
    st.download_button(
        label="ดาวน์โหลด DOCX",
        data=buf.getvalue(),
        file_name=f"{safe_title}.docx",
        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        key="btn_export_download",
    )
    col_cancel, _ = st.columns([1, 4])
    with col_cancel:
        if st.button("ปิด", key="btn_export_cancel", use_container_width=True):
            st.session_state["_toolbar_mode"] = None
            st.rerun()


def _toolbar_save_as() -> None:
    """Render Save As panel: text input for filename + confirm button."""
    st.markdown(
        '<p style="font-size:0.9rem;font-weight:600;font-family:Prompt,sans-serif;'
        'margin-bottom:0.2rem;">บันทึกเป็น...</p>',
        unsafe_allow_html=True,
    )
    default_name = st.session_state.get("editor_title", "") or "untitled"
    filename_input = st.text_input(
        "ชื่อไฟล์ (ไม่ต้องใส่นามสกุล)",
        value=default_name,
        key="toolbar_save_as_name",
        placeholder="ชื่อไฟล์...",
    )
    col_ok, col_cancel, _ = st.columns([1, 1, 3])
    with col_ok:
        if st.button("บันทึก", key="btn_save_as_confirm", use_container_width=True):
            _do_save(filename_input.strip())
    with col_cancel:
        if st.button("ยกเลิก", key="btn_save_as_cancel", use_container_width=True):
            st.session_state["_toolbar_mode"] = None
            st.rerun()


def _do_save(filename: str | None = None) -> None:
    """Write editor content to saves/<slug>.json and show a toast notification."""
    _ensure_saves_dir()
    title = st.session_state.get("editor_title", "") or "untitled"
    content = st.session_state.get("editor_content", "")

    if not filename:
        filename = title

    slug = _slug(filename)
    save_path = _SAVES_DIR / f"{slug}.json"
    payload = {
        "title": title,
        "content": content,
        "saved_at": datetime.now(tz=timezone.utc).isoformat(),
    }
    save_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    st.session_state["_save_filename"] = slug
    st.session_state["_toolbar_mode"] = None
    st.toast(f"บันทึกแล้ว: {slug}.json")
    st.rerun()


def _toolbar_load() -> None:
    """Render Load panel: list saved files and load selected one into editor."""
    _ensure_saves_dir()
    save_files = sorted(_SAVES_DIR.glob("*.json"))

    if not save_files:
        st.info("ยังไม่มีไฟล์ที่บันทึกไว้")
        col_cancel, _ = st.columns([1, 4])
        with col_cancel:
            if st.button("ปิด", key="btn_load_cancel_empty", use_container_width=True):
                st.session_state["_toolbar_mode"] = None
                st.rerun()
        return

    options = [f.stem for f in save_files]
    st.markdown(
        '<p style="font-size:0.9rem;font-weight:600;font-family:Prompt,sans-serif;'
        'margin-bottom:0.2rem;">เลือกไฟล์ที่ต้องการโหลด</p>',
        unsafe_allow_html=True,
    )
    selected = st.selectbox("ไฟล์ที่บันทึกไว้", options=options, key="toolbar_load_select")

    col_ok, col_cancel, _ = st.columns([1, 1, 3])
    with col_ok:
        if st.button("โหลด", key="btn_load_confirm", use_container_width=True):
            save_path = _SAVES_DIR / f"{selected}.json"
            try:
                payload = json.loads(save_path.read_text(encoding="utf-8"))
            except Exception as exc:
                st.error(f"ไม่สามารถโหลดไฟล์ได้: {exc}")
                return
            st.session_state["_editor_pending"] = payload.get("content", "")
            st.session_state["_editor_write_epoch"] = (
                st.session_state.get("_editor_write_epoch", 0) + 1
            )
            st.session_state["_inhibit_sync"] = True
            st.session_state.editor_title = payload.get("title", selected)
            st.session_state["_save_filename"] = selected
            st.session_state["_toolbar_mode"] = None
            st.rerun()
    with col_cancel:
        if st.button("ยกเลิก", key="btn_load_cancel", use_container_width=True):
            st.session_state["_toolbar_mode"] = None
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

    # --- Toolbar (Task 1: 4-button row above title) ---
    # Initialize toolbar-related session state keys
    if "_toolbar_mode" not in st.session_state:
        st.session_state["_toolbar_mode"] = None
    if "_save_filename" not in st.session_state:
        st.session_state["_save_filename"] = None

    tb1, tb2, tb3, tb4, tb5 = st.columns([1, 1, 1, 1, 3])
    with tb1:
        import_btn = st.button("📥 นำเข้า", key="btn_toolbar_import", use_container_width=True)
    with tb2:
        export_btn = st.button("📤 ส่งออก", key="btn_toolbar_export", use_container_width=True)
    with tb3:
        save_btn = st.button("💾 บันทึก", key="btn_toolbar_save", use_container_width=True)
    with tb4:
        load_btn = st.button("📂 โหลด", key="btn_toolbar_load", use_container_width=True)
    # tb5 is spacer

    # Button press: set mode and rerun
    if import_btn:
        st.session_state["_toolbar_mode"] = "import"
        st.rerun()
    if export_btn:
        st.session_state["_toolbar_mode"] = "export"
        st.rerun()
    if save_btn:
        if st.session_state.get("_save_filename"):
            # Direct overwrite save
            _do_save(st.session_state["_save_filename"])
        else:
            st.session_state["_toolbar_mode"] = "save_as"
            st.rerun()
    if load_btn:
        st.session_state["_toolbar_mode"] = "load"
        st.rerun()

    # Toolbar panel rendering (below button row, above title)
    _mode = st.session_state.get("_toolbar_mode")
    if _mode == "import":
        with st.container(border=True):
            _toolbar_import()
    elif _mode == "export":
        with st.container(border=True):
            _toolbar_export()
    elif _mode == "save_as":
        with st.container(border=True):
            _toolbar_save_as()
    elif _mode == "load":
        with st.container(border=True):
            _toolbar_load()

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

    # --- Two-tab structure (Task 1: wrap editor + template UI) ---
    editor_tab, template_tab = st.tabs(["✏️ แก้ไขโครงงานวิจัย", "📝 สร้างงานวิจัย"])

    with editor_tab:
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

    with template_tab:
        # Task 2: Template selector UI
        selected_label = st.selectbox(
            "เลือกส่วนที่ต้องการสร้าง",
            options=list(TEMPLATE_OPTIONS.keys()),
            key="template_section_select",
        )

        extra_instruction = st.text_area(
            "รายละเอียดเพิ่มเติม (ไม่บังคับ)",
            key="template_extra_instruction",
            placeholder="เช่น หัวข้อวิจัย, กลุ่มตัวอย่าง, วัตถุประสงค์...",
            height=80,
        )

        generate_btn = st.button(
            "สร้างเนื้อหา",
            key="btn_template_generate",
            use_container_width=False,
        )

        # Task 3: Prompt construction + Task 4: AI call
        if generate_btn:
            from services.rag import stream_answer

            # Build query
            section_key = TEMPLATE_OPTIONS[selected_label]
            base_prompt = TEMPLATE_PROMPTS[section_key]

            title = st.session_state.get("editor_title", "").strip()
            current_content = st.session_state.get("editor_content", "").strip()
            doc_list = st.session_state.get("doc_list", [])

            context_parts = []
            if title:
                context_parts.append(f"ชื่อเรื่องงานวิจัย: {title}")
            if current_content:
                preview = current_content[:500] + ("..." if len(current_content) > 500 else "")
                context_parts.append(f"เนื้อหาที่มีอยู่แล้ว (สรุป):\n{preview}")
            if extra_instruction.strip():
                context_parts.append(f"รายละเอียดเพิ่มเติมจากผู้ใช้: {extra_instruction.strip()}")

            context_str = "\n\n".join(context_parts)
            query = f"{base_prompt}\n\n{context_str}" if context_str else base_prompt

            with st.spinner("กำลังสร้างเนื้อหา..."):
                gen, _state, _citations = stream_answer(query, doc_list)
                result_text = st.write_stream(gen)
            if result_text:
                st.session_state["template_ai_result"] = {
                    "text": result_text,
                    "section": selected_label,
                }
                st.rerun()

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

    # --- Template Result Panel (Phase 08-01, Task 5) ---
    # Displayed BELOW the editor tabs; requires explicit confirmation before modifying editor_content.
    template_result = st.session_state.get("template_ai_result")
    if template_result:
        st.divider()
        st.markdown(
            '<p style="font-size:0.95rem;font-weight:700;font-family:Prompt,sans-serif;">ผลลัพธ์จากเทมเพลต</p>',
            unsafe_allow_html=True,
        )
        st.caption(f"ส่วน: {template_result['section']}")
        st.warning("การยืนยันจะ **เพิ่มเนื้อหา** ต่อท้ายตัวแก้ไข")
        with st.container(border=True):
            st.markdown(template_result["text"])
        c1, c2 = st.columns([1, 4])
        with c1:
            if st.button("ยืนยัน — เพิ่มเนื้อหา", key="btn_confirm_template", use_container_width=True):
                current = st.session_state.get("editor_content", "")
                sep = "\n\n" if current.strip() else ""
                new_content = current + sep + template_result["text"]
                st.session_state["_editor_pending"] = new_content
                st.session_state["_editor_write_epoch"] = st.session_state.get("_editor_write_epoch", 0) + 1
                st.session_state["_inhibit_sync"] = True
                st.session_state.pop("template_ai_result", None)
                st.rerun()
        with c2:
            if st.button("ยกเลิก", key="btn_cancel_template", use_container_width=True):
                st.session_state.pop("template_ai_result", None)
                st.rerun()

    # --- Expert Review Panel (Phase 09-01) ---
    # Handle pending revision apply before rendering any review UI
    review_result = st.session_state.get("review_ai_result")
    if st.session_state.pop("_review_apply_pending", False) and review_result:
        from services.rag import stream_answer

        review_text = review_result["text"]
        original = review_result["original_content"]
        revise_query = (
            f"แก้ไขเนื้อหางานวิจัยต่อไปนี้ตามคำแนะนำที่ได้รับ "
            f"โดยคงโครงสร้างเดิมไว้ แต่ปรับปรุงจุดอ่อนที่ระบุ\n\n"
            f"คำแนะนำจากการตรวจ:\n{review_text}\n\n"
            f"เนื้อหาเดิม:\n{original}"
        )
        with st.spinner("กำลังแก้ไขตามคำแนะนำ..."):
            gen, _state, _citations = stream_answer(revise_query, [])
            revised_text = st.write_stream(gen)
        if revised_text:
            st.session_state["_editor_pending"] = revised_text
            st.session_state["_editor_write_epoch"] = st.session_state.get("_editor_write_epoch", 0) + 1
            st.session_state["_inhibit_sync"] = True
            st.session_state.pop("review_ai_result", None)
            st.rerun()

    # Review result panel
    review_result = st.session_state.get("review_ai_result")
    if review_result:
        st.divider()
        st.markdown(
            '<p style="font-size:1rem;font-weight:700;font-family:Prompt,sans-serif;">ผลการตรวจงาน</p>',
            unsafe_allow_html=True,
        )
        rendered = _render_review_html(review_result["text"])
        st.markdown(rendered, unsafe_allow_html=True)

        rev_col1, rev_col2 = st.columns([1, 4])
        with rev_col1:
            if st.button("✏️ แก้ไขตามคำแนะนำ", key="btn_apply_review", use_container_width=True):
                st.session_state["_review_apply_pending"] = True
                st.rerun()
        with rev_col2:
            if st.button("ปิด", key="btn_close_review", use_container_width=True):
                st.session_state.pop("review_ai_result", None)
                st.rerun()

    # "ตรวจงาน" button — centered, below all result panels
    st.divider()
    _, center_col, _ = st.columns([2, 1, 2])
    content = st.session_state.get("editor_content", "").strip()
    with center_col:
        review_btn = st.button("🔍 ตรวจงาน", key="btn_review_work", use_container_width=True)

    if review_btn:
        if not content:
            st.warning("กรุณาใส่เนื้อหาในตัวแก้ไขก่อนตรวจงาน")
        else:
            from services.rag import stream_answer

            title = st.session_state.get("editor_title", "").strip()
            title_line = f"ชื่อเรื่อง: {title}\n\n" if title else ""
            query = f"{REVIEW_SYSTEM}\n\n{title_line}เนื้อหาที่ต้องการตรวจ:\n{content}"

            with st.spinner("กำลังตรวจงาน..."):
                gen, _state, _citations = stream_answer(query, [])
                review_text = st.write_stream(gen)
            if review_text:
                st.session_state["review_ai_result"] = {
                    "text": review_text,
                    "original_content": content,
                }
                st.rerun()

    # --- Citation Approval Panel (Phase 10-01) ---
    # Displayed BELOW expert review; requires explicit confirmation before replacing editor_content.
    citation_result = st.session_state.get("citation_ai_result")
    if citation_result:
        st.divider()
        st.markdown(
            '<p style="font-size:1rem;font-weight:700;font-family:Prompt,sans-serif;">ผลการสร้างการอ้างอิง APA7</p>',
            unsafe_allow_html=True,
        )
        original = citation_result["original_content"]
        original_preview = (original[:100] + "...") if len(original) > 100 else original
        st.info(
            f"AI ได้เพิ่มการอ้างอิงจากเอกสาร {citation_result['doc_count']} รายการ\n\n"
            f"**การยืนยันจะแทนที่เนื้อหาทั้งหมด** ในตัวแก้ไขด้วยเนื้อหาที่มีการอ้างอิง"
        )
        with st.expander("ดูเนื้อหาเดิม", expanded=False):
            st.text(original_preview)
        with st.container(border=True):
            st.markdown(citation_result["text"])
        cite_c1, cite_c2 = st.columns([1, 4])
        with cite_c1:
            if st.button("✅ ยืนยัน — ใส่การอ้างอิง", key="btn_confirm_citation", use_container_width=True):
                result_text = citation_result["text"]
                st.session_state["_editor_pending"] = result_text
                st.session_state["_editor_select_start"] = 0
                st.session_state["_editor_select_end"] = len(result_text)
                st.session_state["_inhibit_sync"] = True
                st.session_state["_editor_write_epoch"] = st.session_state.get("_editor_write_epoch", 0) + 1
                st.session_state.pop("citation_ai_result", None)
                st.rerun()
        with cite_c2:
            if st.button("ยกเลิก", key="btn_cancel_citation", use_container_width=True):
                st.session_state.pop("citation_ai_result", None)
                st.rerun()

    # --- "อ้างอิงอัตโนมัติ" Button (Phase 10-01, Task 1) ---
    st.divider()
    _, cite_col, _ = st.columns([2, 1, 2])
    with cite_col:
        cite_btn = st.button("📚 อ้างอิงอัตโนมัติ", key="btn_auto_cite", use_container_width=True)

    if cite_btn:
        cite_content = st.session_state.get("editor_content", "").strip()
        cite_doc_list = st.session_state.get("doc_list", [])
        if not cite_content:
            st.warning("กรุณาใส่เนื้อหาในตัวแก้ไขก่อนสร้างการอ้างอิง")
        elif not cite_doc_list:
            st.warning("กรุณาอัปโหลดเอกสารก่อนใช้งานฟีเจอร์นี้")
        else:
            from services.rag import stream_answer

            # Truncate very long content to avoid token limit issues
            if len(cite_content) > MAX_CONTENT_CHARS:
                st.caption(
                    f"เนื้อหายาวเกิน {MAX_CONTENT_CHARS} ตัวอักษร — ระบบจะวิเคราะห์เฉพาะส่วนแรก"
                )
                cite_content = cite_content[:MAX_CONTENT_CHARS]

            with st.spinner("กำลังวิเคราะห์และสร้างการอ้างอิง..."):
                doc_context = _build_doc_context(cite_doc_list)
                query = CITATION_PROMPT_TEMPLATE.format(
                    doc_context=doc_context, content=cite_content
                )
                gen, _state, _citations = stream_answer(query, cite_doc_list)
                cited_text = st.write_stream(gen)
            if cited_text:
                st.session_state["citation_ai_result"] = {
                    "text": cited_text,
                    "original_content": st.session_state.get("editor_content", "").strip(),
                    "doc_count": len(cite_doc_list),
                }
                st.rerun()
