"""
Functional tests for the Wijaiwai editor panel using Streamlit AppTest.

Tests run headlessly (no browser) using Streamlit's built-in AppTest harness.
All external dependencies (Pinecone, OpenThaiGPT, Google OAuth) are mocked.

Run:
    pytest tests/test_editor_panel.py -v
"""
from streamlit.testing.v1 import AppTest

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from conftest import APP_PATH, all_mocks, make_stream_answer

DEFAULT_TIMEOUT = 20


# ─────────────────────────────────────────────────────────────────────────────
# Session state initialisation
# ─────────────────────────────────────────────────────────────────────────────

class TestEditorInit:
    def test_editor_content_session_state_initialized(self):
        """editor_content session state is present and empty on first load."""
        with all_mocks():
            at = AppTest.from_file(APP_PATH, default_timeout=DEFAULT_TIMEOUT)
            at.run()

        assert "editor_content" in at.session_state
        assert at.session_state["editor_content"] == ""

    def test_editor_title_session_state_initialized(self):
        """editor_title session state is present and empty on first load."""
        with all_mocks():
            at = AppTest.from_file(APP_PATH, default_timeout=DEFAULT_TIMEOUT)
            at.run()

        assert "editor_title" in at.session_state
        assert at.session_state["editor_title"] == ""


# ─────────────────────────────────────────────────────────────────────────────
# Font injection
# ─────────────────────────────────────────────────────────────────────────────

class TestEditorFont:
    def test_sarabun_css_injected(self):
        """Sarabun font-family CSS is injected into the page for the textarea."""
        with all_mocks():
            at = AppTest.from_file(APP_PATH, default_timeout=DEFAULT_TIMEOUT)
            at.run()

        all_markdown = [m.value for m in at.markdown]
        has_sarabun = any("Sarabun" in m and "font-family" in m for m in all_markdown)
        assert has_sarabun, (
            "Expected at least one markdown block with 'Sarabun' and 'font-family'. "
            f"Markdown blocks found: {all_markdown[:3]}"
        )


# ─────────────────────────────────────────────────────────────────────────────
# Custom instruction tab (REQ-030) — Tab 2 of chat panel
# ─────────────────────────────────────────────────────────────────────────────

class TestCustomInstruction:
    def test_custom_instruction_tab_present(self):
        """Custom instruction submit button 'ส่งคำสั่ง' is rendered in the chat panel."""
        with all_mocks():
            at = AppTest.from_file(APP_PATH, default_timeout=DEFAULT_TIMEOUT)
            at.run()
        button_labels = [b.label for b in at.button]
        assert "ส่งคำสั่ง" in button_labels, f"Expected 'ส่งคำสั่ง' button, got: {button_labels}"

    def test_empty_instruction_shows_warning(self):
        """Submitting empty instruction shows Thai warning."""
        with all_mocks():
            at = AppTest.from_file(APP_PATH, default_timeout=DEFAULT_TIMEOUT)
            at.run()
            # Set editor content so only instruction is empty
            at.session_state["editor_content"] = "มีเนื้อหา"
            at.run()
            # Click submit with empty instruction (text area defaults to empty)
            submit_btn = next(b for b in at.button if b.label == "ส่งคำสั่ง")
            submit_btn.click().run()
        warnings = [w.value for w in at.warning]
        assert any("กรุณาใส่คำสั่งก่อน" in w for w in warnings), (
            f"Expected instruction warning, got: {warnings}"
        )

    def test_custom_instruction_replaces_editor_content(self):
        """Custom instruction with content replaces editor_content via stream_answer."""
        mock_fn = make_stream_answer(response_text="เนื้อหาที่แก้ไขแล้ว")
        with all_mocks(stream_fn=mock_fn):
            at = AppTest.from_file(APP_PATH, default_timeout=DEFAULT_TIMEOUT)
            at.run()
            at.session_state["editor_content"] = "เนื้อหาเดิม"
            at.run()
            # Type instruction in the text area
            instr_areas = [ta for ta in at.text_area if ta.key == "custom_instruction_input"]
            assert len(instr_areas) > 0, "custom_instruction_input text area not found"
            instr_areas[0].set_value("ปรับให้เป็นทางการ").run()
            # Click submit
            submit_btn = next(b for b in at.button if b.label == "ส่งคำสั่ง")
            submit_btn.click().run()
        assert at.session_state["editor_content"] == "เนื้อหาที่แก้ไขแล้ว", (
            f"Expected 'เนื้อหาที่แก้ไขแล้ว', got: {at.session_state['editor_content']}"
        )
