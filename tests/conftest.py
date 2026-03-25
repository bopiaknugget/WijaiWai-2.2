"""
Shared pytest fixtures for Wijaiwai tests.

Provides:
- mock_user_info()    — bypasses st.user.is_logged_in for AppTest
- make_stream_answer() — factory for stream_answer() mock
- all_mocks()         — context manager stacking all external-dependency patches
- streamlit_server    — session-scoped Playwright fixture (starts Streamlit on port 8503)
"""
import os
import sys
import time
import subprocess
from contextlib import contextmanager
from unittest.mock import patch, MagicMock

import pytest
import requests as req_lib

# ── Path setup ────────────────────────────────────────────────────────────────
# app.py does sys.path.insert(0, "backend/") at runtime; tests need the same.
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_BACKEND = os.path.join(_ROOT, "backend")
if _BACKEND not in sys.path:
    sys.path.insert(0, _BACKEND)

APP_PATH = os.path.join(_ROOT, "app.py")
TEST_PORT = 8503  # distinct from dev port 8501


# ── AppTest helpers ───────────────────────────────────────────────────────────

def mock_user_info():
    """Return logged-in user dict — patches streamlit.user_info._get_user_info."""
    return {"is_logged_in": True, "email": "test@example.com", "name": "Test User"}


def make_stream_answer(response_text="Mock AI answer", think="", citations=None):
    """
    Return a mock stream_answer(query, doc_list) function.

    The real stream_answer returns (generator, state_dict, citations_list).
    This mock replicates that signature exactly.
    """
    citations = citations or []

    def _fn(query: str, doc_list: list):
        state = {
            "think": think,
            "in_think": False,
            "usage": {"prompt_tokens": 10, "completion_tokens": 20},
        }

        def _gen():
            yield response_text

        return _gen(), state, citations

    return _fn


@contextmanager
def all_mocks(stream_fn=None):
    """
    Context manager that patches all external dependencies used by app.py.

    Patches:
    - streamlit.user_info._get_user_info  → logged-in mock user
    - core.pinecone_client.get_index      → MagicMock index
    - core.pinecone_client.verify_index   → no-op
    - services.storage.list_documents     → empty list
    - services.rag.stream_answer          → configurable mock (optional)

    Usage:
        with all_mocks(stream_fn=make_stream_answer("Hello")) as _:
            at = AppTest.from_file(APP_PATH, default_timeout=20)
            at.run()
    """
    mock_index = MagicMock()

    patches = [
        patch("streamlit.user_info._get_user_info", side_effect=mock_user_info),
        patch("core.pinecone_client.get_index", return_value=mock_index),
        patch("core.pinecone_client.verify_index", return_value=None),
        patch("services.storage.list_documents", return_value=[]),
    ]
    if stream_fn is not None:
        patches.append(patch("services.rag.stream_answer", side_effect=stream_fn))

    # Enter all patches
    started = []
    try:
        for p in patches:
            started.append(p.start())
        yield mock_index
    finally:
        for p in reversed(patches):
            p.stop()


# ── Playwright server fixture ─────────────────────────────────────────────────

@pytest.fixture(scope="session")
def streamlit_server():
    """
    Start the Streamlit app on TEST_PORT with WIJAIWAI_TEST_MODE=1 (bypasses OAuth).
    Session-scoped: one server for the entire Playwright test session.

    Requires: WIJAIWAI_TEST_MODE bypass added to app.py (line ~74).
    Requires: stub env vars (PINECONE_API_KEY, OPENTHAIGPT_API_KEY, etc.)
    """
    env = {
        **os.environ,
        "WIJAIWAI_TEST_MODE": "1",
        # Stub values — APIs are not called in smoke tests (no chat interaction)
        "PINECONE_API_KEY": "test-key-stub",
        "PINECONE_INDEX_NAME": "wijaiwai",
        "OPENTHAIGPT_API_KEY": "test-key-stub",
        "OPENTHAIGPT_URL": "http://localhost:19999/stub",
    }
    cmd = [
        sys.executable, "-m", "streamlit", "run", APP_PATH,
        f"--server.port={TEST_PORT}",
        "--server.headless=true",
        "--server.runOnSave=false",
        "--server.address=127.0.0.1",
    ]
    proc = subprocess.Popen(
        cmd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=_ROOT,
    )
    base_url = f"http://127.0.0.1:{TEST_PORT}"

    # Wait up to 40s for Streamlit health endpoint
    for _ in range(40):
        try:
            r = req_lib.get(f"{base_url}/_stcore/health", timeout=2)
            if r.status_code == 200:
                break
        except Exception:
            pass
        time.sleep(1)
    else:
        proc.terminate()
        stdout, stderr = proc.communicate(timeout=5)
        raise RuntimeError(
            f"Streamlit test server did not start on port {TEST_PORT} within 40s.\n"
            f"stdout: {stdout.decode()[-500:]}\nstderr: {stderr.decode()[-500:]}"
        )

    yield base_url

    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
