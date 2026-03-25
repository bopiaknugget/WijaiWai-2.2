"""
Playwright browser smoke tests for Wijaiwai.

These tests launch a real Chromium browser against a running Streamlit instance
to verify the app renders correctly in a browser environment.

The server fixture in conftest.py starts Streamlit with WIJAIWAI_TEST_MODE=1,
which bypasses Google OAuth and Pinecone initialization.

NOTE: These tests verify layout and UI elements only, not AI response content.
Use test_chat_panel.py (AppTest) for functional chat logic tests.

Run:
    pytest tests/test_smoke_playwright.py -v --headed   # visible browser
    pytest tests/test_smoke_playwright.py -v            # headless (default)
"""
import pytest
from playwright.sync_api import Page, expect

# Streamlit fully hydrates after the WebSocket connects — give it extra time on Windows
HYDRATION_TIMEOUT = 30_000  # ms
NAV_TIMEOUT = 40_000        # ms


def _load_app(page: Page, base_url: str) -> None:
    """Navigate to app and wait for Streamlit to finish hydrating."""
    page.goto(base_url, timeout=NAV_TIMEOUT)
    # Wait for the Streamlit app container to appear
    expect(page.locator(".stApp")).to_be_visible(timeout=HYDRATION_TIMEOUT)
    # Wait for spinner to disappear (app has finished initial render)
    page.wait_for_load_state("networkidle", timeout=NAV_TIMEOUT)


# ─────────────────────────────────────────────────────────────────────────────
# App loads
# ─────────────────────────────────────────────────────────────────────────────

class TestAppLoads:
    def test_app_container_renders(self, page: Page, streamlit_server: str):
        """Streamlit .stApp container appears — app loaded without blank screen."""
        _load_app(page, streamlit_server)
        expect(page.locator(".stApp")).to_be_visible()

    def test_page_title_is_wijaiwai(self, page: Page, streamlit_server: str):
        """Browser tab title is 'WijaiWai'."""
        _load_app(page, streamlit_server)
        expect(page).to_have_title("WijaiWai")

    def test_no_uncaught_js_errors(self, page: Page, streamlit_server: str):
        """No uncaught JavaScript errors on load."""
        js_errors = []
        page.on("pageerror", lambda e: js_errors.append(str(e)))
        _load_app(page, streamlit_server)
        # Filter Streamlit's expected WebSocket noise
        real_errors = [e for e in js_errors if "favicon" not in e.lower()]
        assert real_errors == [], f"Unexpected JS errors: {real_errors}"


# ─────────────────────────────────────────────────────────────────────────────
# Header branding
# ─────────────────────────────────────────────────────────────────────────────

class TestHeaderBranding:
    def test_header_image_present(self, page: Page, streamlit_server: str):
        """At least one <img> element is rendered (header or logo)."""
        _load_app(page, streamlit_server)
        # Wait for any image to appear
        page.wait_for_selector("img", timeout=HYDRATION_TIMEOUT)
        imgs = page.locator("img").all()
        assert len(imgs) > 0, "Expected at least one image element on page"

    def test_header_text_present(self, page: Page, streamlit_server: str):
        """Thai research caption text is visible on the page."""
        _load_app(page, streamlit_server)
        # Use a <p> element specifically — avoids matching the root div container
        caption = page.locator("p").filter(has_text="WijaiWai").first
        expect(caption).to_be_visible(timeout=HYDRATION_TIMEOUT)


# ─────────────────────────────────────────────────────────────────────────────
# Three-column layout
# ─────────────────────────────────────────────────────────────────────────────

class TestThreeColumnLayout:
    def test_chat_input_visible(self, page: Page, streamlit_server: str):
        """st.chat_input() element is present and visible in the right column."""
        _load_app(page, streamlit_server)
        # Streamlit renders chat input with data-testid="stChatInput"
        chat_input = page.locator('[data-testid="stChatInput"]')
        expect(chat_input).to_be_visible(timeout=HYDRATION_TIMEOUT)

    def test_editor_textarea_visible(self, page: Page, streamlit_server: str):
        """st.text_area() for the editor workspace is visible in the center column."""
        _load_app(page, streamlit_server)
        # At least one textarea should be present (editor)
        textarea = page.locator("textarea").first
        expect(textarea).to_be_visible(timeout=HYDRATION_TIMEOUT)

    def test_file_uploader_visible(self, page: Page, streamlit_server: str):
        """st.file_uploader() dropzone is visible in the left column."""
        _load_app(page, streamlit_server)
        uploader = page.locator('[data-testid="stFileUploaderDropzone"]')
        expect(uploader).to_be_visible(timeout=HYDRATION_TIMEOUT)


# ─────────────────────────────────────────────────────────────────────────────
# Chat interaction (browser-level)
# ─────────────────────────────────────────────────────────────────────────────

class TestChatInteraction:
    def test_chat_input_accepts_text(self, page: Page, streamlit_server: str):
        """User can type text into the chat input field."""
        _load_app(page, streamlit_server)
        chat_textarea = page.locator('[data-testid="stChatInput"] textarea')
        expect(chat_textarea).to_be_visible(timeout=HYDRATION_TIMEOUT)
        chat_textarea.fill("test message")
        assert chat_textarea.input_value() == "test message"

    def test_user_message_appears_after_submit(self, page: Page, streamlit_server: str):
        """After pressing Enter, the user message bubble appears in the chat column."""
        _load_app(page, streamlit_server)
        chat_textarea = page.locator('[data-testid="stChatInput"] textarea')
        expect(chat_textarea).to_be_visible(timeout=HYDRATION_TIMEOUT)

        chat_textarea.fill("hello test")
        page.keyboard.press("Enter")

        # User message appears as a chat message bubble (data-testid="stChatMessage")
        user_bubble = page.locator('[data-testid="stChatMessage"]').first
        expect(user_bubble).to_be_visible(timeout=30_000)
        assert "hello" in user_bubble.inner_text().lower()
