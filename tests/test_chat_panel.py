"""
Functional tests for the Wijaiwai chat panel using Streamlit AppTest.

Tests run headlessly (no browser) using Streamlit's built-in AppTest harness.
All external dependencies (Pinecone, OpenThaiGPT, Google OAuth) are mocked.

Run:
    pytest tests/test_chat_panel.py -v
"""
from streamlit.testing.v1 import AppTest

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from conftest import APP_PATH, all_mocks, make_stream_answer

DEFAULT_TIMEOUT = 20


# ─────────────────────────────────────────────────────────────────────────────
# Auth gate
# ─────────────────────────────────────────────────────────────────────────────

class TestAuthGate:
    def test_splash_shown_when_not_logged_in(self):
        """Unauthenticated users see the splash screen with login button."""
        at = AppTest.from_file(APP_PATH, default_timeout=DEFAULT_TIMEOUT)
        at.run()
        # Auth gate fires → splash screen with Google login button
        login_buttons = [b for b in at.button if "Google" in str(b.label)]
        assert len(login_buttons) > 0, "Expected Google login button on splash screen"

    def test_main_layout_renders_when_logged_in(self):
        """Mocked login bypasses OAuth gate and renders the three-column layout."""
        with all_mocks():
            at = AppTest.from_file(APP_PATH, default_timeout=DEFAULT_TIMEOUT)
            at.run()
        assert len(at.exception) == 0, f"App raised exception: {at.exception}"
        # Chat panel header "แชทกับ AI" should be present
        headers = [h.value for h in at.header]
        assert any("AI" in h for h in headers), f"Expected chat header, got: {headers}"


# ─────────────────────────────────────────────────────────────────────────────
# Chat input and response
# ─────────────────────────────────────────────────────────────────────────────

class TestChatInput:
    def test_submitting_message_calls_stream_answer(self):
        """User query triggers stream_answer and stores response in session state."""
        mock_fn = make_stream_answer(response_text="RAG คือการค้นหาข้อมูล")

        with all_mocks(stream_fn=mock_fn):
            at = AppTest.from_file(APP_PATH, default_timeout=DEFAULT_TIMEOUT)
            at.run()
            at.chat_input[0].set_value("RAG คืออะไร").run()

        messages = at.session_state["chat_messages"]
        assistant_msgs = [m for m in messages if m["role"] == "assistant"]
        assert len(assistant_msgs) == 1
        assert assistant_msgs[0]["content"] == "RAG คือการค้นหาข้อมูล"

    def test_user_message_stored_in_history(self):
        """User's question is saved in chat_messages before the AI response."""
        with all_mocks(stream_fn=make_stream_answer()):
            at = AppTest.from_file(APP_PATH, default_timeout=DEFAULT_TIMEOUT)
            at.run()
            at.chat_input[0].set_value("สวัสดี AI").run()

        messages = at.session_state["chat_messages"]
        user_msgs = [m for m in messages if m["role"] == "user"]
        assert len(user_msgs) == 1
        assert user_msgs[0]["content"] == "สวัสดี AI"

    def test_chat_messages_initialised_empty(self):
        """chat_messages session state starts as an empty list on first load."""
        with all_mocks():
            at = AppTest.from_file(APP_PATH, default_timeout=DEFAULT_TIMEOUT)
            at.run()

        assert "chat_messages" in at.session_state
        assert at.session_state["chat_messages"] == []


# ─────────────────────────────────────────────────────────────────────────────
# Citations
# ─────────────────────────────────────────────────────────────────────────────

class TestCitations:
    def test_citations_stored_on_assistant_message(self):
        """Citations returned by stream_answer are stored on the assistant message."""
        citations = [
            "1. [เอกสารวิจัย A] — chunk 0/5",
            "2. [เอกสารวิจัย B] — chunk 2/3",
        ]
        mock_fn = make_stream_answer(citations=citations)

        with all_mocks(stream_fn=mock_fn):
            at = AppTest.from_file(APP_PATH, default_timeout=DEFAULT_TIMEOUT)
            at.run()
            at.chat_input[0].set_value("พบเอกสารอะไรบ้าง?").run()

        messages = at.session_state["chat_messages"]
        last = messages[-1]
        assert last["role"] == "assistant"
        assert last["citations"] == citations

    def test_no_citations_when_empty_list(self):
        """When stream_answer returns no citations, assistant message has empty list."""
        mock_fn = make_stream_answer(citations=[])

        with all_mocks(stream_fn=mock_fn):
            at = AppTest.from_file(APP_PATH, default_timeout=DEFAULT_TIMEOUT)
            at.run()
            at.chat_input[0].set_value("คำถามทั่วไป").run()

        messages = at.session_state["chat_messages"]
        last = messages[-1]
        assert last["citations"] == []


# ─────────────────────────────────────────────────────────────────────────────
# Think-tag (AI reasoning chain)
# ─────────────────────────────────────────────────────────────────────────────

class TestThinkTag:
    def test_think_content_stored_separately(self):
        """Think-tag content is stored in 'think' key, separate from response text."""
        mock_fn = make_stream_answer(
            response_text="คำตอบสุดท้าย",
            think="ขั้นตอนที่ 1: วิเคราะห์บริบท. ขั้นตอนที่ 2: สังเคราะห์ข้อมูล",
        )

        with all_mocks(stream_fn=mock_fn):
            at = AppTest.from_file(APP_PATH, default_timeout=DEFAULT_TIMEOUT)
            at.run()
            at.chat_input[0].set_value("อธิบายงานวิจัย").run()

        messages = at.session_state["chat_messages"]
        last = messages[-1]
        assert "ขั้นตอน" in last["think"]
        assert last["content"] == "คำตอบสุดท้าย"

    def test_empty_think_when_no_reasoning(self):
        """When no think-tag content, think field is empty string."""
        mock_fn = make_stream_answer(response_text="ตอบตรงๆ", think="")

        with all_mocks(stream_fn=mock_fn):
            at = AppTest.from_file(APP_PATH, default_timeout=DEFAULT_TIMEOUT)
            at.run()
            at.chat_input[0].set_value("คำถาม").run()

        messages = at.session_state["chat_messages"]
        last = messages[-1]
        assert last["think"] == ""


# ─────────────────────────────────────────────────────────────────────────────
# Token usage
# ─────────────────────────────────────────────────────────────────────────────

class TestTokenUsage:
    def test_token_usage_stored_as_string(self):
        """Token usage is formatted and stored as 'tokens' key on assistant message."""
        with all_mocks(stream_fn=make_stream_answer()):
            at = AppTest.from_file(APP_PATH, default_timeout=DEFAULT_TIMEOUT)
            at.run()
            at.chat_input[0].set_value("test").run()

        messages = at.session_state["chat_messages"]
        last = messages[-1]
        # make_stream_answer provides usage: {prompt_tokens: 10, completion_tokens: 20}
        assert "10" in last["tokens"]
        assert "20" in last["tokens"]


# ─────────────────────────────────────────────────────────────────────────────
# Multi-turn conversation
# ─────────────────────────────────────────────────────────────────────────────

class TestMultiTurn:
    def test_second_message_appends_to_history(self):
        """Sending two messages results in 4 entries: user, assistant, user, assistant."""
        mock_fn = make_stream_answer(response_text="ตอบ")

        with all_mocks(stream_fn=mock_fn):
            at = AppTest.from_file(APP_PATH, default_timeout=DEFAULT_TIMEOUT)
            at.run()
            at.chat_input[0].set_value("ข้อความที่ 1").run()
            at.chat_input[0].set_value("ข้อความที่ 2").run()

        messages = at.session_state["chat_messages"]
        assert len(messages) == 4
        assert messages[0]["role"] == "user"
        assert messages[1]["role"] == "assistant"
        assert messages[2]["role"] == "user"
        assert messages[3]["role"] == "assistant"
