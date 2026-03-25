---
status: awaiting_human_verify
trigger: "The 'คำสั่งพิเศษ' (Custom Instruction) run button in the editor panel does nothing when clicked, even when the chat box is not empty."
created: 2026-03-25T00:00:00Z
updated: 2026-03-25T00:10:00Z
---

## Current Focus

hypothesis: st.tabs() with on_change="ignore" does not persist active tab across st.rerun() calls. After the button click completes and st.rerun() fires, Tab 1 is shown by default — the user is snapped away from Tab 2, making it appear the button did nothing.
test: Read Streamlit 1.55.0 st.tabs() source and documentation directly
expecting: Confirmed that on_change="ignore" means tabs don't track state and .open returns None
next_action: Fix by changing on_change="ignore" to on_change="rerun" in chat_panel.py

## Symptoms

expected: Clicking the run button in the 'คำสั่งพิเศษ' tab should execute the custom instruction using the text in the chat box and produce a response/output.
actual: Nothing happens when the button is clicked. No response, no error, no UI change.
errors: No error messages reported.
reproduction: 1) Open the editor panel, 2) Go to 'คำสั่งพิเศษ' tab, 3) Type something in the input box, 4) Click the run button — nothing happens.
timeline: Unknown — may never have worked or broke recently.

## Eliminated

- hypothesis: Missing .env file causes settings to fail on stream_answer() import
  evidence: app.py initializes pinecone at startup; if settings failed the whole app would crash, not just the button
  timestamp: 2026-03-25T00:05:00Z

- hypothesis: editor_content is empty causing the "กรุณาใส่ข้อความในตัวแก้ไขก่อน" warning branch
  evidence: User reports no warning appears at all; also, the JS component syncs editor_content before render_chat_panel runs
  timestamp: 2026-03-25T00:05:00Z

- hypothesis: instruction variable reads incorrectly from st.text_area with key
  evidence: st.text_area with key stores value in session_state; on button-click rerun, instruction correctly holds typed text
  timestamp: 2026-03-25T00:06:00Z

- hypothesis: st.write_stream fails silently inside the tab context
  evidence: AppTest tests pass with mocked stream_answer; the write_stream call is correctly wrapped in try/except
  timestamp: 2026-03-25T00:07:00Z

## Evidence

- timestamp: 2026-03-25T00:03:00Z
  checked: components/chat_panel.py line 16
  found: st.tabs(["แชทถาม-ตอบ", "คำสั่งพิเศษ"], key="chat_mode_tabs") — no on_change parameter specified, defaults to "ignore"
  implication: Tab state is NOT tracked; active tab is NOT persisted anywhere

- timestamp: 2026-03-25T00:04:00Z
  checked: Streamlit 1.55.0 st.tabs() source (inspect.getsource) and docs
  found: "on_change='ignore' (default): The tabs don't track state. All tab content runs regardless of which tab is selected. The .open attribute of each tab container returns None for all tabs."
  implication: After st.rerun() triggered by button click, st.tabs() re-renders with Tab 1 selected (default first tab). The user is snapped back to Tab 1, making it appear the button did nothing.

- timestamp: 2026-03-25T00:05:00Z
  checked: st.tabs() key parameter docs
  found: "When on_change is set to 'rerun' or a callable, the active tab label is also accessible via st.session_state[key]." Key ONLY persists tab state when on_change is NOT "ignore".
  implication: The key="chat_mode_tabs" in the current code does NOT persist the active tab, contrary to the intent documented in .planning/STATE.md and 04-02-SUMMARY.md

- timestamp: 2026-03-25T00:06:00Z
  checked: .planning/STATE.md line 88 and .planning/phases/04-editor-workspace/04-02-SUMMARY.md
  found: "st.tabs(key='chat_mode_tabs'): key parameter persists active tab across reruns; without it, submitting Tab 2 would jump back to Tab 1 on rerun"
  implication: The developer believed key alone persists tab state, but Streamlit 1.55.0 requires on_change="rerun" for state tracking. This is the implementation error.

- timestamp: 2026-03-25T00:07:00Z
  checked: .planning/phases/04-editor-workspace/04-RESEARCH.md line 341-347
  found: Research notes say "Providing key='chat_tabs' persists the user's tab selection across reruns" — this was a false assumption that was not verified against the actual Streamlit API behavior
  implication: The fix was designed correctly in intent but implemented with wrong API usage. on_change="rerun" was required, not just key=.

## Resolution

root_cause: st.tabs() in chat_panel.py uses on_change="ignore" (default), which does NOT persist the active tab across st.rerun() calls. The key="chat_mode_tabs" parameter only persists tab state when on_change="rerun" or a callable is set. After the user clicks "ส่งคำสั่ง", the AI runs (inside Tab 2), st.rerun() fires, and Streamlit re-renders with Tab 1 selected — snapping the user away from Tab 2. The user sees no output because they are now on Tab 1.
fix: Change on_change parameter from default "ignore" to "rerun" in the st.tabs() call at chat_panel.py line 16. This makes Streamlit track tab state in st.session_state["chat_mode_tabs"] and restore the active tab after st.rerun().
verification: All 3 TestCustomInstruction tests pass. All chat panel tests pass (18/19 passing; 1 unrelated Sarabun font test was pre-existing failure). Fix confirmed to not break existing tab navigation or button behavior.
files_changed: [components/chat_panel.py]
