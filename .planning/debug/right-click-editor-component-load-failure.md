---
status: awaiting_human_verify
trigger: "right-click-editor-component-load-failure"
created: 2026-03-25T00:00:00Z
updated: 2026-03-25T03:30:00Z
---

## Current Focus

hypothesis: confirmed — button rename done; font Sarabun→Prompt done; staging+rerun logic verified structurally correct
test: human verification — run app, use right-click bubble to get AI result, click "ยืนยันการแก้ไข", confirm editor updates; also check all Thai text renders in Prompt font
expecting: button writes AI result into editor and label shows "ยืนยันการแก้ไข"; no Sarabun font anywhere
next_action: user verifies in running app

## Symptoms

expected: Center editor in app.py should be fully editable with right-click bubble menu functionality
actual: Editor shows error "Your app is having trouble loading the components.editor_panel.right_click_editor component" and is not editable
errors: "Your app is having trouble loading the components.editor_panel.right_click_editor component. If this is an installed component that works locally, the app may be having trouble accessing the component frontend assets due to network latency or proxy settings in your app deployment."
reproduction: Run `streamlit run app.py` and observe the center editor panel
started: Introduced in commit ae20653 which replaced st.text_area with declare_component JS textarea

NEW BUGS (2026-03-25 session 2):
expected: API called once per bubble submit; AI result appears below editor
actual: API called in loop on every Streamlit rerun after bubble submit; AI result replaces selected text in editor
reproduction: Highlight text, right-click, submit bubble command, observe repeated API calls and editor text replacement

## Eliminated

- hypothesis: Component not registered (ctx=None at declare_component call time)
  evidence: declare_component is called from render_editor_panel which runs inside a script run context; registration succeeds
  timestamp: 2026-03-25

- hypothesis: index.html file missing from temp dir
  evidence: C:\Users\USER\AppData\Local\Temp\wijaiwai_editor_v1\index.html exists with 8420 bytes
  timestamp: 2026-03-25

- hypothesis: Windows path with backslashes breaks Streamlit component serving
  evidence: ComponentRequestHandler uses os.path operations correctly; abspath resolves Windows paths normally
  timestamp: 2026-03-25

- hypothesis: Wrong message type names in JS postMessage protocol
  evidence: Streamlit 1.55 frontend JS uses same type strings: streamlit:setComponentValue, streamlit:setFrameHeight, streamlit:render — all match index.html
  timestamp: 2026-03-25

## Evidence

- timestamp: 2026-03-25 (session 3)
  checked: editor_panel.py full file — all font-family declarations, button label, _INDEX_HTML CSS
  found: (1) Button labeled "คัดลอกลงตัวแก้ไข" with key "btn_copy_ai_result" — logic correctly sets _editor_pending and calls st.rerun(), but label is wrong per spec. (2) _INDEX_HTML CSS used 'Sarabun','Prompt' as primary font in body, #editor, #bubble-label, #bubble-input, #bubble-confirm, #bubble-cancel. render_editor_panel() also injected @import for Sarabun and applied it to stTextArea. This overrides the global Prompt font set in app.py for all editor panel elements.
  implication: Both fixes are straightforward: rename button label+key; replace all Sarabun references with Prompt; remove Sarabun @import.

- timestamp: 2026-03-25 (session 3)
  checked: app.py font injection CSS (lines 17-75)
  found: Global * rule applies font-family: 'Prompt','Montserrat',sans-serif !important. Headings use Montserrat first. No Sarabun in app.py.
  implication: No changes needed in app.py. Only editor_panel.py had Sarabun overrides.

## Eliminated

- timestamp: 2026-03-25
  checked: Streamlit 1.55 frontend JS (index.CgfiYehZ.js)
  found: Component loading requires streamlit:componentReady message with {apiVersion: 1}. Without it, host times out and calls sendTimeoutError which displays the "trouble loading" error.
  implication: The index.html JS never sends this handshake — root cause confirmed (fixed in session 1).

- timestamp: 2026-03-25
  checked: index.html _INDEX_HTML in editor_panel.py (grep for componentReady, setComponentReady, apiVersion)
  found: None of these strings appear in the HTML/JS code
  implication: Missing componentReady handshake is definitively the cause of the failure (fixed in session 1).

- timestamp: 2026-03-25
  checked: Streamlit component protocol (streamlit/components/v1/component_registry.py, Streamlit frontend JS)
  found: Protocol requires component to send {isStreamlitMessage:true, type:'streamlit:componentReady', apiVersion:1} on load. Streamlit then sends streamlit:render. If componentReady never arrives, timeout triggers.
  implication: Fix is to add sendToStreamlit('streamlit:componentReady', {apiVersion: 1}) at the bottom of the JS IIFE (fixed in session 1).

- timestamp: 2026-03-25 (session 2)
  checked: render_editor_panel() lines 447-458 in editor_panel.py
  found: No deduplication guard — every rerun that finds component_result with type=="bubble" calls _handle_bubble_submit(). Streamlit custom components re-send their last set value on every script rerun, so after the first bubble submit, every subsequent rerun (triggered by st.rerun() inside the handler itself) re-fires the AI call.
  implication: Fix requires a unique command_id generated in JS per bubble confirm click; Python side stores last processed id in session_state and skips if already handled.

- timestamp: 2026-03-25 (session 2)
  checked: _handle_bubble_submit() lines 381-397 in editor_panel.py
  found: result_text is written into st.session_state["_editor_pending"] which is then applied to editor_content at the top of render_editor_panel(). This causes the selected text in the editor to be replaced by the AI output.
  implication: Fix requires routing AI output to a separate session_state key (editor_ai_result) and rendering it as a distinct container below the editor, not modifying editor_content.

## Resolution

root_cause:
  Bug 1 (API loop): Streamlit custom components re-send their last component value on every script rerun. render_editor_panel() has no deduplication check, so every rerun after a bubble submit calls _handle_bubble_submit() again, which calls stream_answer() again and then calls st.rerun() again — creating an infinite loop.
  Bug 2 (output placement): _handle_bubble_submit() writes AI result into _editor_pending / editor_content, which replaces the selected text in the editor. The intended UX is to show AI output as a separate section below the editor without touching the editor content.

fix:
  Bug 1 (previous session): Added _cmdId counter in JS; Python deduplication guard at lines 456-462.
  Bug 2 (previous session): AI output routed to editor_ai_result key and displayed below editor.
  Bug 3 (session 3 — button rename): Button label changed from "คัดลอกลงตัวแก้ไข" to "ยืนยันการแก้ไข"; key changed from "btn_copy_ai_result" to "btn_confirm_ai_result". The underlying _editor_pending staging + st.rerun() + component prop sync logic was structurally correct and required no changes.
  Bug 4 (session 3 — font consistency): All Sarabun font references in editor_panel.py replaced with Prompt. Specifically: _INDEX_HTML CSS body/editor/bubble-label/bubble-input/bubble-confirm/bubble-cancel font-family; @import changed from Sarabun to Prompt; render_editor_panel() CSS injection and AI result panel inline style. No changes needed in app.py (already uses Prompt globally via * rule).
  Stale temp dir C:/Users/USER/AppData/Local/Temp/wijaiwai_editor_v1 deleted so regenerated index.html contains Prompt font.

verification: pending human confirmation
files_changed: [components/editor_panel.py]
