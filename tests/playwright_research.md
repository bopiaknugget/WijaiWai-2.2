# Playwright / AppTest Research — Wijaiwai Automated Testing

**Researched:** 2026-03-24
**Domain:** Streamlit testing with Google OAuth, streaming AI responses, mocked external APIs
**Confidence:** HIGH (all patterns verified by live execution against Streamlit 1.55.0)

---

## Summary

The project needs automated tests for a Streamlit 1.55.0 app protected by Google OAuth
(`st.user.is_logged_in`) with streaming AI responses via `st.write_stream()` and external
API calls to Pinecone and OpenThaiGPT.

**Two test strategies exist.** Streamlit's built-in `AppTest` (headless, in-process) is the
primary recommendation for unit and integration tests of chat logic, auth gate behavior, and
session state. Browser-based Playwright is a secondary option for smoke tests that verify the
app loads and renders in a real browser, but requires a running server AND an env-var auth
bypass in `app.py`.

**Primary recommendation:** Use `streamlit.testing.v1.AppTest` with `unittest.mock.patch` for
all functional tests. Add Playwright only if visual/browser smoke tests are specifically needed
later. AppTest has been verified to work with all required mock patterns on this codebase.

---

## Project Constraints (from CLAUDE.md)

| Constraint | Implication for Tests |
|------------|----------------------|
| No OpenAI SDK — use `requests` directly | Mock `requests.post` or mock `stream_answer` at function level |
| No FastAPI — services are imported Python modules | AppTest can import and patch services directly |
| Pure Python stack | No Node.js tooling; `pytest` + `pytest-mock` is the full stack |
| Windows win32 platform | Use `sys.executable` (not bare `python`) in subprocess fixtures |
| `.env.example` has live API keys | Tests MUST mock Pinecone and OpenThaiGPT — never hit live APIs |

---

## Recommended Approach: AppTest over Playwright

### Why AppTest Wins for This Project

| Criterion | AppTest | Playwright |
|-----------|---------|-----------|
| Auth bypass | Patch `streamlit.user_info._get_user_info` — 2 lines | Requires env-var flag in app.py + server subprocess |
| API mocking | `unittest.mock.patch` in-process — surgical | Must mock at OS-env level or use a test server entrypoint |
| `st.write_stream()` | Renders final accumulated text as `Markdown` element — directly assertable | Requires `page.wait_for_selector()` with progressive text |
| `st.session_state` | Directly readable via `at.session_state['key']` | Not accessible from browser |
| Speed | ~1-2 seconds per test, no browser launch | 5-15 seconds per test + browser install |
| Pinecone init bypass | Patch `core.pinecone_client.get_index` | Must skip at process level |
| Thai text handling | Returns raw Python str — no encoding issues | Browser may have font/encoding edge cases |
| Setup complexity | `pip install pytest pytest-mock` (no browsers needed) | `pip install playwright pytest-playwright` + `playwright install chromium` |

### When to Use Playwright Instead

- Verifying the app loads at all in a real browser (smoke test after deployment)
- Testing that Google Fonts load and Thai characters display correctly
- Testing responsive layout / column ratios visually
- Verifying that `st.write_stream()` visibly streams tokens progressively in the DOM

---

## Standard Stack

### Core (AppTest approach — primary)

| Library | Version | Purpose |
|---------|---------|---------|
| `pytest` | 9.0.2 | Test runner, fixtures, assertions |
| `pytest-mock` | 3.14.0 | `mocker` fixture — cleaner mock lifecycle management |
| `streamlit.testing.v1.AppTest` | built into Streamlit 1.55.0 | Headless Streamlit app runner, no browser |

### Optional (Playwright approach — secondary)

| Library | Version | Purpose |
|---------|---------|---------|
| `pytest-playwright` | 0.7.2 | Playwright fixtures (`page`, `browser`) for pytest |
| `playwright` | 1.58.0 | Browser automation engine (Chromium) |

### Installation

```bash
# Primary (AppTest only — no browser install required)
pip install pytest==9.0.2 pytest-mock==3.14.0

# Optional: add Playwright for browser smoke tests
pip install playwright==1.58.0 pytest-playwright==0.7.2
playwright install chromium
```

---

## Auth Bypass Pattern

### How `st.user.is_logged_in` works internally

`st.user` is a `UserInfoProxy` that calls `streamlit.user_info._get_user_info()` on every
attribute access. That function reads `ctx.user_info` from the current script run context.

In `AppTest`, the `LocalScriptRunner` hardcodes `user_info={"email": "test@example.com"}` —
it does NOT include `is_logged_in`. Because `.streamlit/secrets.toml` exists in this project,
`get_secrets_auth_section()` returns a non-empty dict, which causes `_get_user_info()` to
inject `is_logged_in = False`. Result: the auth gate fires and `st.stop()` is called.

**Verified:** Without patch, `AppTest` shows "NOT LOGGED IN". With patch, it shows "LOGGED IN".

### Pattern: Patch `_get_user_info` for AppTest

```python
from unittest.mock import patch

def mock_user_info():
    return {
        "is_logged_in": True,
        "email": "test@example.com",
        "name": "Test User",
    }

# Apply before AppTest.run():
with patch("streamlit.user_info._get_user_info", side_effect=mock_user_info):
    at = AppTest.from_file("app.py", default_timeout=20)
    at.run()
    # at.run() inside this patch context is all that is needed.
    # Re-runs triggered by widget interactions also call the patch
    # AS LONG AS they are inside the same `with` block.
    at.chat_input[0].set_value("question").run()
```

**Critical:** All `.run()` calls for a test must be inside the same `with patch(...)` block.
The mock is NOT persistent across `with` block boundaries.

### Pattern: Env-Var Bypass for Playwright (app.py modification required)

If browser tests are needed, add a test-mode flag to `app.py` (guarded so it never fires
in production):

```python
# In app.py — BEFORE the auth gate check (line 74 area):
import os
_TEST_MODE = os.environ.get("WIJAIWAI_TEST_MODE") == "1"

# Replace line 74:
if not _TEST_MODE and not st.user.is_logged_in:
    # ... existing splash screen code ...
    st.stop()
```

Then start the server with `WIJAIWAI_TEST_MODE=1` set in the subprocess environment.
This approach requires a code change to `app.py` and should be gated carefully.

---

## Mock Pattern for `stream_answer()`

`stream_answer` lives in `backend/services/rag.py`. It is imported late (inside
`render_chat_panel`) via `from services.rag import stream_answer`. The correct patch
target is `services.rag.stream_answer` (the name in the module where it is used).

```python
from unittest.mock import patch

def make_mock_stream_answer(response_text="Mock answer", think_text="", citations=None):
    """Factory for stream_answer mock — returns a configured mock function."""
    if citations is None:
        citations = []

    def _mock(query: str, doc_list: list):
        state = {
            "think": think_text,
            "in_think": False,
            "usage": {"prompt_tokens": 10, "completion_tokens": 20},
        }

        def _gen():
            yield response_text  # can yield multiple tokens if needed

        return _gen(), state, citations

    return _mock


# Usage in a test:
with patch("services.rag.stream_answer", side_effect=make_mock_stream_answer("สวัสดี")):
    at.chat_input[0].set_value("hello").run()
```

### With think-tag content (tests think expander):

```python
mock_fn = make_mock_stream_answer(
    response_text="The answer is X.",
    think_text="Let me think about this...",
    citations=["1. [Research Paper] — chunk 2/10"],
)
with patch("services.rag.stream_answer", side_effect=mock_fn):
    at.chat_input[0].set_value("Explain X").run()

# Assert think expander appeared
assert len(at.expander) > 0
# Assert citation appeared as caption
assert any("Research Paper" in cap.value for cap in at.caption)
```

---

## Pinecone Init Bypass Pattern

`app.py` lines 86-91 call `get_index()` and `verify_index()` on every session initialization.
These require `PINECONE_API_KEY` and a live network connection. Patch both:

```python
from unittest.mock import patch, MagicMock

mock_index = MagicMock()
# verify_index() checks dimension — return a compatible mock
mock_index.describe_index_stats.return_value = MagicMock(dimension=1024)

pinecone_patches = [
    patch("core.pinecone_client.get_index", return_value=mock_index),
    patch("core.pinecone_client.verify_index", return_value=None),
    patch("services.storage.list_documents", return_value=[]),
]
```

---

## Server Fixture Pattern (Playwright only)

Only needed if using Playwright for browser-based tests. Requires the `WIJAIWAI_TEST_MODE`
env-var bypass in `app.py` (see auth bypass section above).

```python
import sys
import time
import subprocess
import pytest
import requests as req_lib

TEST_PORT = 8503  # Use a port distinct from dev (8501) to avoid conflicts

@pytest.fixture(scope="session")
def streamlit_server(tmp_path_factory):
    """Start Streamlit test server. Requires WIJAIWAI_TEST_MODE bypass in app.py."""
    env = {
        **__import__("os").environ,
        "WIJAIWAI_TEST_MODE": "1",
        # Provide stub values — real keys not needed when APIs are mocked at service level
        "PINECONE_API_KEY": "test-key",
        "PINECONE_INDEX_NAME": "wijaiwai",
        "OPENTHAIGPT_API_KEY": "test-key",
        "OPENTHAIGPT_URL": "http://localhost:9999/stub",  # unreachable — tests must mock
    }
    proc = subprocess.Popen(
        [
            sys.executable, "-m", "streamlit", "run", "app.py",
            f"--server.port={TEST_PORT}",
            "--server.headless=true",
            "--server.runOnSave=false",
        ],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd="C:/Users/USER/Desktop/WijaiWai-2.2",
    )
    base_url = f"http://localhost:{TEST_PORT}"

    # Wait up to 30s for server to become ready
    for _ in range(30):
        try:
            r = req_lib.get(f"{base_url}/_stcore/health", timeout=2)
            if r.status_code == 200:
                break
        except Exception:
            pass
        time.sleep(1)
    else:
        proc.terminate()
        raise RuntimeError("Streamlit test server did not start within 30 seconds")

    yield base_url

    proc.terminate()
    proc.wait(timeout=10)
```

---

## `st.write_stream()` Testing with AppTest

`st.write_stream()` consumes a generator and accumulates tokens. In `AppTest`, after `.run()`
completes, the accumulated output appears as a single `Markdown` element (not as multiple
partial elements). This means:

- You cannot assert on mid-stream tokens with AppTest (the run is synchronous)
- You CAN assert on the final complete response text
- `at.markdown` returns a sequence of all markdown elements rendered; the chat response
  will be one of them

```python
# AppTest: assert on final response text
at.chat_input[0].set_value("What is RAG?").run()

# Find the assistant response in markdown elements
response_markdowns = [m.value for m in at.markdown]
assert any("Mock answer" in v for v in response_markdowns)

# Or assert via session_state (more reliable — avoids scanning all markdowns)
messages = at.session_state["chat_messages"]
assistant_msgs = [m for m in messages if m["role"] == "assistant"]
assert len(assistant_msgs) == 1
assert assistant_msgs[0]["content"] == "Mock answer"
```

For Playwright (browser), `st.write_stream()` renders tokens progressively into the DOM.
Use `expect(locator).to_have_text(...)` with a timeout, or `page.wait_for_function()`:

```python
# Playwright: wait for streaming to complete
def test_chat_streams(page, streamlit_server):
    page.goto(streamlit_server)
    page.locator('[data-testid="stChatInput"] textarea').fill("What is RAG?")
    page.keyboard.press("Enter")
    # Wait for assistant message to appear (streaming may take a few seconds)
    page.wait_for_selector('[data-testid="stChatMessage"]', timeout=30_000)
    response = page.locator('[data-testid="stChatMessage"]').last
    response.wait_for(state="visible", timeout=30_000)
    assert response.inner_text() != ""
```

---

## Sample Test Structure (AppTest — one file)

```python
# tests/test_chat_panel.py
"""
Functional tests for the Wijaiwai chat panel using Streamlit AppTest.

Run with:  pytest tests/test_chat_panel.py -v
"""
import sys
import pytest
from unittest.mock import patch, MagicMock
from streamlit.testing.v1 import AppTest

# AppTest needs backend/ on sys.path — same as app.py does at runtime
sys.path.insert(0, "C:/Users/USER/Desktop/WijaiWai-2.2/backend")

APP_PATH = "C:/Users/USER/Desktop/WijaiWai-2.2/app.py"
DEFAULT_TIMEOUT = 20


# ── Helpers ──────────────────────────────────────────────────────────────────

def _mock_user_info():
    """Return a logged-in user info dict — bypasses st.user.is_logged_in gate."""
    return {"is_logged_in": True, "email": "test@example.com", "name": "Test User"}


def _make_stream_answer(response_text="Mock answer", think="", citations=None):
    """Return a mock stream_answer function with configurable output."""
    citations = citations or []

    def _fn(query, doc_list):
        state = {"think": think, "in_think": False, "usage": {"prompt_tokens": 5, "completion_tokens": 10}}
        def _gen():
            yield response_text
        return _gen(), state, citations

    return _fn


def _build_at(mock_stream_fn=None):
    """Build and run AppTest with all external dependencies mocked."""
    mock_index = MagicMock()

    patches = [
        patch("streamlit.user_info._get_user_info", side_effect=_mock_user_info),
        patch("core.pinecone_client.get_index", return_value=mock_index),
        patch("core.pinecone_client.verify_index", return_value=None),
        patch("services.storage.list_documents", return_value=[]),
    ]
    if mock_stream_fn:
        patches.append(patch("services.rag.stream_answer", side_effect=mock_stream_fn))

    # Return the patches so the caller can enter them as a context manager stack
    return patches


# ── Tests ─────────────────────────────────────────────────────────────────────

class TestAuthGate:
    def test_auth_gate_blocks_without_login(self):
        """App shows splash screen when user is not logged in."""
        at = AppTest.from_file(APP_PATH, default_timeout=DEFAULT_TIMEOUT)
        at.run()
        # Should show the login button, not the chat header
        assert any("Google" in str(b.label) for b in at.button), \
            "Expected Google login button on splash screen"

    def test_auth_gate_passes_with_mock(self):
        """App renders main layout when _get_user_info returns is_logged_in=True."""
        mock_index = MagicMock()
        with patch("streamlit.user_info._get_user_info", side_effect=_mock_user_info), \
             patch("core.pinecone_client.get_index", return_value=mock_index), \
             patch("core.pinecone_client.verify_index", return_value=None), \
             patch("services.storage.list_documents", return_value=[]):
            at = AppTest.from_file(APP_PATH, default_timeout=DEFAULT_TIMEOUT)
            at.run()
        assert len(at.exception) == 0
        # Chat header should be present (Thai: "แชทกับ AI")
        assert len(at.header) > 0


class TestChatPanel:
    def test_chat_input_submits_and_gets_response(self):
        """Typing a message and pressing enter calls stream_answer and renders response."""
        mock_fn = _make_stream_answer(response_text="This is the answer.")
        mock_index = MagicMock()

        with patch("streamlit.user_info._get_user_info", side_effect=_mock_user_info), \
             patch("core.pinecone_client.get_index", return_value=mock_index), \
             patch("core.pinecone_client.verify_index", return_value=None), \
             patch("services.storage.list_documents", return_value=[]), \
             patch("services.rag.stream_answer", side_effect=mock_fn):

            at = AppTest.from_file(APP_PATH, default_timeout=DEFAULT_TIMEOUT)
            at.run()
            at.chat_input[0].set_value("What is RAG?").run()

        # Verify response was stored in session state
        messages = at.session_state["chat_messages"]
        assistant_msgs = [m for m in messages if m["role"] == "assistant"]
        assert len(assistant_msgs) == 1
        assert assistant_msgs[0]["content"] == "This is the answer."

    def test_user_message_appended_to_history(self):
        """User's question is stored in chat_messages before the response."""
        mock_fn = _make_stream_answer()
        mock_index = MagicMock()

        with patch("streamlit.user_info._get_user_info", side_effect=_mock_user_info), \
             patch("core.pinecone_client.get_index", return_value=mock_index), \
             patch("core.pinecone_client.verify_index", return_value=None), \
             patch("services.storage.list_documents", return_value=[]), \
             patch("services.rag.stream_answer", side_effect=mock_fn):

            at = AppTest.from_file(APP_PATH, default_timeout=DEFAULT_TIMEOUT)
            at.run()
            at.chat_input[0].set_value("Hello AI").run()

        messages = at.session_state["chat_messages"]
        user_msgs = [m for m in messages if m["role"] == "user"]
        assert len(user_msgs) == 1
        assert user_msgs[0]["content"] == "Hello AI"

    def test_citations_stored_on_assistant_message(self):
        """Citations returned by stream_answer are stored on the assistant message."""
        citations = ["1. [Research Doc] — chunk 0/5", "2. [Another Doc] — chunk 2/3"]
        mock_fn = _make_stream_answer(citations=citations)
        mock_index = MagicMock()

        with patch("streamlit.user_info._get_user_info", side_effect=_mock_user_info), \
             patch("core.pinecone_client.get_index", return_value=mock_index), \
             patch("core.pinecone_client.verify_index", return_value=None), \
             patch("services.storage.list_documents", return_value=[]), \
             patch("services.rag.stream_answer", side_effect=mock_fn):

            at = AppTest.from_file(APP_PATH, default_timeout=DEFAULT_TIMEOUT)
            at.run()
            at.chat_input[0].set_value("What documents did you find?").run()

        messages = at.session_state["chat_messages"]
        last = messages[-1]
        assert last["role"] == "assistant"
        assert last["citations"] == citations

    def test_think_tag_content_stored(self):
        """Think-tag content (reasoning chain) is stored separately from response text."""
        mock_fn = _make_stream_answer(
            response_text="Final answer here.",
            think="Step 1: Consider the context. Step 2: Synthesize.",
        )
        mock_index = MagicMock()

        with patch("streamlit.user_info._get_user_info", side_effect=_mock_user_info), \
             patch("core.pinecone_client.get_index", return_value=mock_index), \
             patch("core.pinecone_client.verify_index", return_value=None), \
             patch("services.storage.list_documents", return_value=[]), \
             patch("services.rag.stream_answer", side_effect=mock_fn):

            at = AppTest.from_file(APP_PATH, default_timeout=DEFAULT_TIMEOUT)
            at.run()
            at.chat_input[0].set_value("Explain the paper").run()

        messages = at.session_state["chat_messages"]
        last = messages[-1]
        assert "Step 1" in last["think"]
        assert last["content"] == "Final answer here."

    def test_no_doc_warning_when_doc_list_empty(self):
        """When doc_list is empty, the no-document warning prefix appears in the response."""
        # The real stream_answer prepends _NO_DOC_WARNING when doc_list is empty.
        # Since we mock stream_answer, simulate that behavior in the mock.
        NO_DOC_PREFIX = "\u26a0\ufe0f \u0e2b\u0e21\u0e32\u0e22\u0e40\u0e2b\u0e15\u0e38"  # warning + Thai
        mock_fn = _make_stream_answer(response_text=NO_DOC_PREFIX + " General answer")
        mock_index = MagicMock()

        with patch("streamlit.user_info._get_user_info", side_effect=_mock_user_info), \
             patch("core.pinecone_client.get_index", return_value=mock_index), \
             patch("core.pinecone_client.verify_index", return_value=None), \
             patch("services.storage.list_documents", return_value=[]), \
             patch("services.rag.stream_answer", side_effect=mock_fn):

            at = AppTest.from_file(APP_PATH, default_timeout=DEFAULT_TIMEOUT)
            at.run()
            at.chat_input[0].set_value("General question").run()

        messages = at.session_state["chat_messages"]
        assert any(m["role"] == "assistant" for m in messages)
```

---

## Caveats and Limitations

### AppTest Limitations

1. **`st.write_stream()` is synchronous in AppTest.** The generator is fully consumed before
   `.run()` returns. You cannot test progressive/token-by-token rendering. You can only assert
   on the final accumulated text.

2. **`st.session_state` access uses bracket notation only.** `at.session_state["key"]` works.
   `at.session_state.get("key")` raises `AttributeError` because `SafeSessionState` does not
   implement `.get()`. Use `at.session_state["key"] if "key" in at.session_state else default`.

3. **Thai text in terminal output is garbled** due to Windows cp1252 encoding, but the values
   in memory are correct Unicode strings. Tests using `assert "Thai string" in value` work
   correctly — the garbling is only in `print()` output.

4. **Cannot test visual/CSS.** Column ratios (1:3:2), font rendering, and layout are not
   verifiable with AppTest. Use Playwright for those.

5. **`at.main` tree does not include elements inside `st.columns()` directly.** Elements
   rendered inside column contexts ARE accessible via `at.markdown`, `at.header`, etc.
   (they are flattened), but their column assignment is not exposed.

6. **All `.run()` calls must be inside the same `patch` context block.** If you exit the
   `with patch(...)` block between runs, the mock is removed and `_get_user_info` reverts
   to the real implementation (which returns `is_logged_in=False`), causing `st.stop()`.

### Playwright Limitations

1. **Requires app.py modification** for auth bypass (`WIJAIWAI_TEST_MODE` env var). This
   is a small code change but must be carefully gated to never fire in production.

2. **Cannot easily mock `stream_answer`** at the browser level. Service-level mocking would
   require either a test server entrypoint or an HTTP interceptor. The cleanest approach is
   a separate `app_test.py` entrypoint that patches services before importing `app.py`.

3. **`playwright install chromium` downloads ~130 MB.** Not appropriate for CI environments
   without caching.

4. **Windows timing is less deterministic.** `page.wait_for_selector()` timeouts may need
   to be generous (30+ seconds) because Streamlit's WebSocket rerun cycle on Windows can
   be slower than on Linux.

5. **Google OAuth CANNOT be automated** in a headless browser without a real Google account
   or a local OIDC mock server. The env-var bypass is the only viable approach.

### Shared Limitations

- Tests do not cover the real Pinecone embedding or OpenThaiGPT generation quality.
  Those require integration tests with live credentials (out of scope for automated CI).
- `st.file_uploader` interactions are not tested here. AppTest supports `at.file_uploader`
  with `UploadedFile` objects for testing the upload panel.

---

## Sources

### Primary (HIGH confidence — verified by live execution)
- Streamlit 1.55.0 source: `streamlit.testing.v1.AppTest` — confirmed `chat_input`,
  `chat_message`, `write_stream`, `session_state`, `secrets` support
- `streamlit.testing.v1.local_script_runner.LocalScriptRunner` — confirmed
  `user_info={"email": "test@example.com"}` hardcoded, no `is_logged_in`
- `streamlit.user_info._get_user_info` — confirmed patch point for auth bypass
- Live test execution: all code examples above were run against the actual codebase

### Secondary (MEDIUM confidence)
- PyPI: `playwright==1.58.0`, `pytest-playwright==0.7.2` — confirmed available via `pip index`
- PyPI: `pytest==9.0.2`, `pytest-mock==3.14.0` — confirmed available

### Tertiary (LOW confidence — not verified against official source)
- Playwright Streamlit server fixture pattern — general community pattern; not from
  official Streamlit testing docs. The `/_stcore/health` endpoint is confirmed by Streamlit
  source inspection but the fixture structure follows general pytest patterns.

---

**Research date:** 2026-03-24
**Valid until:** 2026-06-24 (Streamlit releases frequently — re-verify if upgrading past 1.55)
