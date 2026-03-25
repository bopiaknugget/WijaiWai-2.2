---
status: awaiting_human_verify
trigger: "custom-instruction-result-streams-wrong-location"
created: 2026-03-25T00:00:00Z
updated: 2026-03-25T00:00:00Z
---

## Current Focus

hypothesis: chat_panel.py tab_custom calls st.write_stream(gen) inline, which renders output in the chat panel column. Then sets _editor_pending and reruns, which means the editor just gets the raw result with no confirmation step. Two bugs: (1) streaming in wrong place, (2) no confirmation UI before overwriting.
test: Read editor_panel.py confirm flow for the AI action buttons vs bubble result. The action buttons skip confirmation and go straight to _editor_pending; the bubble result stores to editor_ai_result and shows a confirm/cancel UI below the editor.
expecting: Custom instruction should match the bubble result pattern: store result in a session state key, trigger rerun, let editor_panel render a confirmation UI below the editor.
next_action: Implement fix in chat_panel.py (store to custom_instruction_ai_result, trigger rerun without streaming inline) and editor_panel.py (render confirmation UI for custom_instruction_ai_result below the editor).

## Symptoms

expected: Result streams into the editor panel (like แก้ไขcontent/เพิ่มcontent behavior). After streaming, a confirmation UI appears BELOW the editor. Confirmation UI warns user what will change. User clicks confirm → editor updates. User clicks cancel → editor unchanged.
actual: Result streams below the chat box in the chat panel, not into the editor. No confirmation flow.
errors: No errors — just wrong behavior/location.
reproduction: 1. Open editor panel, type some content. 2. Switch to คำสั่งพิเศษ tab in right chat panel. 3. Type a custom instruction. 4. Click ส่งคำสั่ง. 5. Result appears below chat box instead of editor.
started: Always present — issue #2 was never implemented correctly.

## Eliminated

- hypothesis: streaming was happening in editor_panel.py
  evidence: st.write_stream(gen) is called inside tab_custom in chat_panel.py, which renders in the right column
  timestamp: 2026-03-25T00:00:00Z

- hypothesis: _editor_pending set correctly but confirmation was missing
  evidence: _editor_pending is set after streaming completes in chat_panel.py, bypassing confirmation entirely — pattern is wrong; should use editor_ai_result like the bubble flow
  timestamp: 2026-03-25T00:00:00Z

## Evidence

- timestamp: 2026-03-25T00:00:00Z
  checked: components/chat_panel.py lines 108-138 (tab_custom block)
  found: st.write_stream(gen) called inline in chat panel column; _editor_pending set after; no confirmation step
  implication: streaming renders in chat panel right column, editor gets content immediately without user confirmation

- timestamp: 2026-03-25T00:00:00Z
  checked: components/editor_panel.py lines 513-562 (AI Result Panel / bubble output)
  found: editor_ai_result stores {text, mode, selection, cursor_position, instruction}; renders a confirm/cancel UI with ยืนยันการแก้ไข and ล้างผลลัพธ์ buttons; confirm applies to editor via _editor_pending + _editor_write_epoch
  implication: This is the correct pattern to replicate for custom instruction

- timestamp: 2026-03-25T00:00:00Z
  checked: components/editor_panel.py lines 490-511 (AI action buttons)
  found: ขยายข้อความ/สรุปข้อความ/แก้ไขข้อความ stream via st.write_stream in editor_panel (center column), then set _editor_pending directly without confirmation
  implication: These buttons replace content immediately with no confirm step — custom instruction should differ: it needs confirmation because the user may not expect full replacement

## Resolution

root_cause: chat_panel.py tab_custom streams the AI result inline inside the right column (chat panel) using st.write_stream(). It then sets _editor_pending directly, bypassing any confirmation. The streaming location is wrong (chat column instead of editor column) and no confirmation step exists.

fix:
1. In chat_panel.py tab_custom: replace st.write_stream() with a spinner + collect the full result without streaming display, then store to st.session_state["custom_instruction_ai_result"] = {text, instruction, original_content} and st.rerun().
2. In editor_panel.py: add a new confirmation block that reads custom_instruction_ai_result and renders a warning + confirm/cancel UI below the editor (mirroring the editor_ai_result block).
3. Confirm button: sets _editor_pending to result text, increments _editor_write_epoch, clears custom_instruction_ai_result, reruns.
4. Cancel button: clears custom_instruction_ai_result, reruns.

verification: awaiting human confirmation
files_changed: [components/chat_panel.py, components/editor_panel.py]
