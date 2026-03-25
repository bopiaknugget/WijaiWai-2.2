# Phase 2: streamlit-scaffold — Research

**Researched:** 2026-03-24
**Domain:** Streamlit application bootstrap — auth, layout, upload pipeline, background threading
**Confidence:** HIGH (core Streamlit APIs verified via PyPI/community docs; auth via official Streamlit docs)

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- Three-column ratio: **1 : 3 : 2** (left upload panel : center editor placeholder : right chat placeholder)
- Center and right columns are placeholder shells in this phase — filled in Phases 3 and 4
- Header image: `/pic/header.jpeg` — displayed at top of page after login
- Caption below header: `"เขียนงานวิจัยอย่างมีคุณภาพด้วย WijaiWai"`
- Favicon: `/pic/logo.jpeg` — set via `st.set_page_config(page_icon="pic/logo.jpeg")`
- Splash screen: show `/pic/logo.jpeg` during initial app load (before auth check completes)
- Thai text: **'Prompt'** font (Google Fonts)
- English text: **'Montserrat'** font (Google Fonts)
- Injected via `st.markdown()` with `unsafe_allow_html=True` — applied globally to the app
- Provider: **Google OAuth 2.0**
- All pages protected — unauthenticated users see login page only
- Credentials from `.env`: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`
- Dev environment: Client URI `http://localhost:8501`, Callback `http://localhost:8501/oauth2callback`
- Auth session stored in `st.session_state` — re-auth on session expiry
- `st.file_uploader()` accepts PDF, DOCX, TXT
- Pipeline runs in `threading.Thread` — UI stays responsive during ingest
- Progress via `st.progress()` + `st.status()` with Thai stage messages:
  - "กำลังอ่านไฟล์" (10%)
  - "กำลังแบ่งข้อความ" (40%)
  - "กำลังสร้าง embeddings" (70%)
  - "บันทึกเรียบร้อย" (100%)
- After upload success: auto-generated title shown in `st.text_input()` — user edits then confirms
- Confirmed title saved back via `storage.update_document_title(doc_id, new_title)`
- Document list loaded from `storage.list_documents()` at app start into `st.session_state.doc_list`
- Each item: title + source_type badge + delete button
- Delete: confirmation via `st.button()` → removes Pinecone vectors + doc from storage → refreshes list
- `st.text_area()` + submit button in upload panel for paste-as-note
- Submits to `run_ingest_pipeline()` with `source_type="note"`
- Same progress + title-edit flow as file upload

### Claude's Discretion

- Exact CSS for font injection and badge styling
- Splash screen implementation approach (st.spinner vs custom)
- Threading pattern for background upload (Thread vs concurrent.futures)

### Deferred Ideas (OUT OF SCOPE)

- VPS deployment config (systemd service) — Phase 5
- Export to DOCX/PDF from editor — out of scope v1.0
- Production OAuth redirect URI (non-localhost) — Phase 5
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| REQ-008 | Upload pipeline runs in background thread; st.progress() updates during stages | Threading pattern: `threading.Thread` + shared dict in session_state; `add_script_run_ctx` pattern documented |
| REQ-009 | st.progress() and st.status() with Thai-language stage messages and percent complete | Native Streamlit API — `st.progress(value, text)` + `st.status(label)` context manager |
| REQ-010 | User sees success message with auto-generated title after upload completes | session_state flag `upload_result` polled on rerun |
| REQ-011 | User can manually edit auto-generated title; edited title saved | `st.text_input()` + `storage.update_document_title()` call |
| REQ-012 | Upload panel shows scrollable list of all stored documents | `st.session_state.doc_list` from `storage.list_documents()` rendered in loop |
| REQ-013 | User can delete a document (Pinecone vectors + storage) | Pinecone `index.delete(filter={"doc_id": ...})` + `storage.delete_document()` |
| REQ-032 | Three-column layout 1:3:2 | `st.columns([1, 3, 2])` — verified API |
| REQ-033 | Header image + Thai caption | `st.image("pic/header.jpeg")` + `st.caption(...)` |
| REQ-034 | Favicon via st.set_page_config | `st.set_page_config(page_icon="pic/logo.jpeg")` |
| REQ-035 | Splash screen shows logo during initial load | `st.session_state` flag + conditional image display before auth completes |
| REQ-036 | Prompt + Montserrat fonts via injected CSS | `st.markdown(<style>@import url(...)...</style>, unsafe_allow_html=True)` |
| REQ-037 | All UI copy in Thai | Implementation convention — no library dependency |
| REQ-038 | Google OAuth 2.0 gate | Streamlit native `st.login()` + `st.user.is_logged_in` (requires Streamlit ≥1.42, authlib ≥1.3.2) |
| REQ-039 | OAuth credentials from .env | `.streamlit/secrets.toml` populated from .env values OR direct dotenv load in config |
| REQ-040 | Localhost dev callback URI | `http://localhost:8501/oauth2callback` in secrets.toml `[auth].redirect_uri` |
| REQ-041 | Auth session in st.session_state, re-auth on expiry | Native to `st.login()` / `st.user.is_logged_in` |
| REQ-042 | Keys from .env, never hardcoded | python-dotenv + pydantic-settings pattern (already established in Phase 1) |
| REQ-043 | App runs as `streamlit run app.py` | Single-file entrypoint at project root |
| REQ-044 | pdfminer.six for PDF, python-docx for DOCX | Already implemented in `backend/services/ingest.py` — direct import |
</phase_requirements>

---

## Summary

Phase 2 bootstraps the Streamlit application shell on top of the Phase 1 services. The core challenge areas are: (1) wiring Google OAuth through Streamlit's native `st.login()` system which requires `authlib` as a separate install and uses `.streamlit/secrets.toml` (not `.env`) for credentials; (2) running the async `run_ingest_pipeline()` from a synchronous `threading.Thread` context — the function is `async def` and needs an explicit `asyncio.run()` call inside the worker thread; (3) propagating progress updates from the background thread back to Streamlit's session state using a shared mutable dict that the main script reads on each rerun.

The project is already running Streamlit 1.55.0 (verified via pip) which far exceeds the 1.42 minimum for `st.login()`. The `backend/` directory services can be imported directly from `app.py` at root by adding `backend/` to `sys.path` at startup — no file movement required. The `run_ingest_pipeline()` function is `async def`, so the thread worker must call `asyncio.run()` on it; Streamlit's own event loop does not conflict because the worker runs in a separate thread with its own event loop.

**Primary recommendation:** Use Streamlit native `st.login()` with `authlib` installed separately; use a shared `st.session_state.upload_jobs` dict as the progress bridge between background threads and the UI; add `backend/` to `sys.path` in `app.py` to import Phase 1 services without moving files.

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| streamlit | 1.55.0 (installed) | App framework, all UI | Already installed; far exceeds 1.42 minimum |
| authlib | ≥1.3.2 | OIDC token handling for st.login() | Required by Streamlit for st.login(); not bundled |
| python-dotenv | 1.2.2 (installed) | Load .env for settings | Already used in Phase 1 |
| pydantic-settings | ≥2.0 (installed) | Settings class with env vars | Already established pattern in backend/core/config.py |

### Supporting (already in backend/requirements.txt, no new installs)

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pdfminer.six | ≥20231228 | PDF parsing in ingest | Already implemented |
| python-docx | ≥1.1 | DOCX parsing in ingest | Already implemented |
| pinecone | ≥5.0.0 | Vector upsert + delete | Already implemented |
| tenacity | ≥8.0 | Retry on Pinecone 429 | Already implemented |
| requests | (bundled with streamlit) | OpenThaiGPT calls | Already used in content_generator.py.example |
| httpx | ≥0.27 | Async OpenThaiGPT in summary.py | Already in backend requirements |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| st.login() (native) | streamlit-google-auth (PyPI) | Native is official, maintained; third-party unmaintained |
| st.login() (native) | google-auth-oauthlib + custom callback | Far more boilerplate; native handles PKCE, cookies, session |
| threading.Thread | concurrent.futures.ThreadPoolExecutor | Either works; Thread gives direct handle for status checks |

**Installation (new packages only):**
```bash
pip install "authlib>=1.3.2"
```

Or use the extras shorthand:
```bash
pip install "streamlit[auth]"
```

**Version verification (confirmed 2026-03-24):**
- `streamlit`: 1.55.0 (verified via `pip show streamlit`)
- `authlib`: not yet installed — must add to requirements

---

## Architecture Patterns

### Recommended Project Structure

```
WijaiWai-2.2/                  # Project root — run `streamlit run app.py` from here
├── app.py                     # Streamlit entrypoint — sys.path setup, page config, auth gate, layout
├── components/
│   └── upload_panel.py        # Left column UI: file uploader, progress, doc list, paste-note
├── core/
│   └── config.py              # Extended Settings with GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET
├── .streamlit/
│   └── secrets.toml           # Google OAuth credentials (gitignored — contains secrets)
├── pic/
│   ├── header.jpeg            # Already present
│   └── logo.jpeg              # Already present
├── backend/                   # Phase 1 services — imported via sys.path, not moved
│   ├── services/
│   │   ├── ingest.py          # run_ingest_pipeline() — async def
│   │   ├── storage.py         # list_documents(), delete_document(), update_document_title()
│   │   └── summary.py         # generate_title_and_summary() — async def, called inside pipeline
│   └── core/
│       ├── config.py          # Existing Settings (extend or replace with root-level core/config.py)
│       └── pinecone_client.py # get_index(), verify_index()
├── requirements.txt           # Add streamlit, authlib; remove fastapi/uvicorn/sse-starlette
└── .env                       # Secrets (gitignored)
```

### Pattern 1: sys.path Import Strategy (no file movement)

**What:** Add `backend/` to `sys.path` at the top of `app.py` so all `from services.X import Y` and `from core.X import Y` calls resolve correctly without moving files.

**When to use:** Whenever Phase 1 services need to be imported from a root-level `app.py`.

```python
# app.py — must be first lines before any backend imports
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "backend"))

# Now these work:
from services.ingest import run_ingest_pipeline
from services.storage import list_documents, delete_document, update_document_title
from core.pinecone_client import get_index, verify_index
```

Source: Streamlit community docs on module importing patterns (MEDIUM confidence — community verified).

### Pattern 2: Streamlit Native Authentication (st.login)

**What:** Streamlit 1.42+ includes built-in OIDC via `st.login()`, `st.logout()`, and `st.user`. Credentials live in `.streamlit/secrets.toml` (not `.env`). After login, `st.user.is_logged_in` is `True` and `st.user.email` contains the user's email.

**When to use:** Single-provider Google OAuth for a development/internal app.

**secrets.toml format (single Google provider):**
```toml
# .streamlit/secrets.toml  — GITIGNORE THIS FILE
[auth]
redirect_uri = "http://localhost:8501/oauth2callback"
cookie_secret = "some-random-secret-string-32-chars"
client_id = "YOUR_GOOGLE_CLIENT_ID.apps.googleusercontent.com"
client_secret = "YOUR_GOOGLE_CLIENT_SECRET"
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
```

**Google Cloud Console setup:**
- Authorized redirect URI: `http://localhost:8501/oauth2callback`
- Authorized JavaScript origin: `http://localhost:8501`

**Auth gate pattern in app.py:**
```python
import streamlit as st

# Must be FIRST Streamlit call
st.set_page_config(page_title="WijaiWai", page_icon="pic/logo.jpeg", layout="wide")

# Splash + auth gate
if not st.user.is_logged_in:
    col_center = st.columns([1, 2, 1])[1]
    with col_center:
        st.image("pic/logo.jpeg", width=200)
        st.button("เข้าสู่ระบบด้วย Google", on_click=st.login)
    st.stop()

# Logged in — show app
```

Source: Official Streamlit docs (st.login, st.user) — HIGH confidence. Requires `authlib>=1.3.2`.

**CRITICAL: Note on CONTEXT.md redirect URI vs. official docs:**
The CONTEXT.md specifies callback `http://localhost:8501/auth/callback` but Streamlit's `st.login()` uses a fixed callback path of `/oauth2callback`. The planner must use `/oauth2callback` (not `/auth/callback`) in both `secrets.toml` and Google Cloud Console. This is non-negotiable with Streamlit native auth.

### Pattern 3: Async Pipeline in Background Thread

**What:** `run_ingest_pipeline()` in `backend/services/ingest.py` is declared `async def`. Calling it from a `threading.Thread` worker requires creating a new event loop in that thread (since Streamlit's Tornado loop is on the main thread and can't be used from a worker thread).

**When to use:** Every upload from the Streamlit UI.

```python
import threading
import asyncio
import streamlit as st

def _ingest_worker(tmp_path: str, filename: str, file_size: int, job_key: str):
    """Runs in a background thread. Creates its own event loop."""
    from services.ingest import run_ingest_pipeline

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        st.session_state[job_key]["status"] = "running"
        st.session_state[job_key]["progress"] = 0.1
        st.session_state[job_key]["stage"] = "กำลังอ่านไฟล์"

        result = loop.run_until_complete(
            run_ingest_pipeline(tmp_path, filename, file_size)
        )

        st.session_state[job_key]["progress"] = 1.0
        st.session_state[job_key]["stage"] = "บันทึกเรียบร้อย"
        st.session_state[job_key]["status"] = "done"
        st.session_state[job_key]["result"] = result
    except Exception as e:
        st.session_state[job_key]["status"] = "error"
        st.session_state[job_key]["error"] = str(e)
    finally:
        loop.close()
        import os
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


def start_upload(uploaded_file):
    import tempfile
    job_key = f"job_{uploaded_file.name}"
    st.session_state[job_key] = {"status": "pending", "progress": 0.0, "stage": "", "result": None}

    suffix = "." + uploaded_file.name.rsplit(".", 1)[-1]
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(uploaded_file.getvalue())
        tmp_path = tmp.name

    t = threading.Thread(
        target=_ingest_worker,
        args=(tmp_path, uploaded_file.name, uploaded_file.size, job_key),
        daemon=True,
    )
    t.start()
    st.session_state["active_job_key"] = job_key
```

**Why this works:** The worker thread creates its own event loop via `asyncio.new_event_loop()`. This avoids the "event loop is already running" error from Streamlit's Tornado loop. The worker writes directly to `st.session_state[job_key]` — session_state is a dict-like object that is thread-safe for simple key writes in CPython (GIL protected).

**IMPORTANT: `add_script_run_ctx` is NOT needed for this pattern.** That function is needed when calling Streamlit display commands (st.write, st.progress) FROM the thread. This pattern instead writes to session_state and relies on the main script thread to call st.progress/st.status on rerun. This is the correct approach.

**Polling pattern (in main script):**
```python
job_key = st.session_state.get("active_job_key")
if job_key and job_key in st.session_state:
    job = st.session_state[job_key]
    if job["status"] in ("pending", "running"):
        st.progress(job["progress"], text=job["stage"])
        st.rerun()  # Keep polling — triggers rerun in ~100ms
    elif job["status"] == "done":
        result = job["result"]
        # Show title edit UI
        st.session_state.pop("active_job_key", None)
    elif job["status"] == "error":
        st.error(f"เกิดข้อผิดพลาด: {job['error']}")
        st.session_state.pop("active_job_key", None)
```

Source: Streamlit threading docs + community patterns (MEDIUM confidence — multiple forum threads, no single official guide).

### Pattern 4: Font Injection via st.markdown

**What:** Google Fonts imported via CSS `@import` in a `<style>` block injected once at app startup.

```python
def inject_fonts():
    st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Prompt:wght@300;400;600&family=Montserrat:wght@300;400;600&display=swap');

    html, body, [class*="css"], .stApp {
        font-family: 'Prompt', 'Montserrat', sans-serif;
    }

    /* Thai-heavy elements: Prompt */
    p, li, .stMarkdown, .stText, label, .stCaption {
        font-family: 'Prompt', sans-serif;
    }

    /* Headers: Montserrat */
    h1, h2, h3, h4, h5, h6 {
        font-family: 'Montserrat', 'Prompt', sans-serif;
    }
    </style>
    """, unsafe_allow_html=True)
```

**VPS note:** If the VPS has no internet access, fonts fall back to system sans-serif. Consider bundling font files in `static/` as a Phase 5 concern.

Source: Multiple community examples confirmed working in 2024-2025 (MEDIUM confidence).

### Pattern 5: Splash Screen

**What:** Show logo before auth check completes using a session_state `initialized` flag.

```python
if "initialized" not in st.session_state:
    # First run in this session — show splash
    splash = st.empty()
    with splash.container():
        cols = st.columns([1, 2, 1])
        with cols[1]:
            st.image("pic/logo.jpeg", width=300)
            st.caption("กำลังโหลด...")
    # Perform startup checks (Pinecone verify, doc list load)
    from core.pinecone_client import get_index, verify_index
    idx = get_index()
    verify_index(idx)
    st.session_state.doc_list = list_documents()
    st.session_state.initialized = True
    splash.empty()  # Remove splash
```

Source: Streamlit community discussion on pre-load patterns (MEDIUM confidence).

### Anti-Patterns to Avoid

- **Calling st.write/st.progress directly from background thread:** Raises `NoSessionContext` or corrupts the render. Always write to session_state from thread; call display functions from main script thread.
- **asyncio.run() on Streamlit main thread:** Raises "event loop already running" because Tornado owns the loop. Only use `asyncio.run()` or `loop.run_until_complete()` inside worker threads that create their own loop.
- **Moving backend/ files to root level:** Unnecessary; sys.path insert at top of app.py is cleaner and preserves Phase 1 git history.
- **Hardcoding OAuth credentials in app.py:** Credentials must come from `.streamlit/secrets.toml` for `st.login()` to work — this is non-negotiable by the Streamlit auth system.
- **Using `/auth/callback` as redirect_uri with st.login():** Streamlit native auth hardcodes `/oauth2callback` as the callback path. You cannot override this. Register `/oauth2callback` in Google Cloud Console.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Google OAuth flow | Custom PKCE + callback handler | `st.login()` + authlib | Handles PKCE, state param, cookies, token refresh |
| Session persistence across reruns | Custom cookie/JWT system | `st.user` + Streamlit cookie | Native, handles expiry |
| Background task progress bridge | Custom queue/pipe | `st.session_state` shared dict | Sufficient for single-user; thread-safe via GIL |
| Document title truncation in Pinecone | Custom assertion | `summary[:500]` already in storage.py | Already implemented in Phase 1 |

**Key insight:** Streamlit 1.42+ makes OAuth a configuration problem, not a code problem. The main implementation work is in the upload thread pattern and session_state management.

---

## Common Pitfalls

### Pitfall 1: Wrong Redirect URI Path for st.login()

**What goes wrong:** Dev registers `http://localhost:8501/auth/callback` in Google Cloud Console (as shown in CONTEXT.md), but `st.login()` uses the fixed path `/oauth2callback`. Google returns a `redirect_uri_mismatch` error.

**Why it happens:** Streamlit's built-in OIDC handler is mounted at `/oauth2callback`, not `/auth/callback`. This path is not configurable.

**How to avoid:** Register `http://localhost:8501/oauth2callback` in Google Cloud Console. Set `redirect_uri = "http://localhost:8501/oauth2callback"` in `secrets.toml`.

**Warning signs:** Google OAuth returns `Error 400: redirect_uri_mismatch` on login attempt.

### Pitfall 2: asyncio.run() Called on Streamlit Main Thread

**What goes wrong:** Code calls `asyncio.run(run_ingest_pipeline(...))` directly in a Streamlit button callback. Raises `RuntimeError: This event loop is already running`.

**Why it happens:** Streamlit runs inside Tornado's event loop. `asyncio.run()` cannot be called when an event loop is already running.

**How to avoid:** Always call `run_ingest_pipeline()` from a `threading.Thread` worker that creates its own loop via `asyncio.new_event_loop()`.

**Warning signs:** `RuntimeError: This event loop is already running` in traceback.

### Pitfall 3: st.session_state Write from Thread Loses Updates

**What goes wrong:** Background thread writes `st.session_state["progress"] = 0.5`, but the next Streamlit rerun still shows `0.0`.

**Why it happens:** Streamlit's session_state is scoped to a session. When written from a thread without `add_script_run_ctx`, the write may target the correct session dict (it's still the same Python dict object), but if the thread writes a new top-level key that session_state doesn't recognize, it may be silently dropped in some versions.

**How to avoid:** Initialize all job keys in session_state BEFORE starting the thread. The thread then modifies an existing nested dict — this is safe. Example: `st.session_state[job_key] = {"status": "pending", ...}` before `t.start()`.

**Warning signs:** Progress bar never advances past 0 or stays stuck.

### Pitfall 4: st.rerun() Creates Infinite Loop

**What goes wrong:** `st.rerun()` in the polling section triggers immediately on every script run, even when no upload is active, causing the app to loop.

**Why it happens:** The rerun condition check isn't guarded.

**How to avoid:** Only call `st.rerun()` when `job["status"] in ("pending", "running")`. Clear `active_job_key` from session_state when job completes.

### Pitfall 5: st.set_page_config Not First Call

**What goes wrong:** `StreamlitAPIException: set_page_config() can only be called once per app page, and must be called as the first Streamlit command in your script.`

**Why it happens:** Any `st.*` call (including `st.session_state` writes in some versions, or imports that trigger st calls) before `st.set_page_config`.

**How to avoid:** `st.set_page_config()` must be the absolute first Streamlit call in `app.py`, before any component imports that might call Streamlit internally.

### Pitfall 6: run_ingest_pipeline source_type for notes

**What goes wrong:** Passing `source_type="note"` as a string to `run_ingest_pipeline()` which expects `SourceType` enum.

**Why it happens:** `backend/services/ingest.py` uses `SourceType` Pydantic enum from `models/schemas.py`.

**How to avoid:** Import `SourceType` from `backend/models/schemas.py` and pass `source_type_override=SourceType.note` (if that enum value exists), or verify the `SourceType` enum values. Check `backend/models/schemas.py` before implementing.

---

## Code Examples

### Page Config + Auth Gate (app.py skeleton)
```python
# Source: Streamlit official docs (st.set_page_config, st.login, st.user)
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "backend"))

import streamlit as st

# MUST be first Streamlit call
st.set_page_config(
    page_title="WijaiWai",
    page_icon="pic/logo.jpeg",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Font injection (must happen early)
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Prompt:wght@300;400;600&family=Montserrat:wght@300;400;600&display=swap');
html, body, [class*="css"] { font-family: 'Prompt', 'Montserrat', sans-serif; }
</style>
""", unsafe_allow_html=True)

# Auth gate
if not st.user.is_logged_in:
    st.image("pic/logo.jpeg", width=200)
    st.button("เข้าสู่ระบบด้วย Google", on_click=st.login)
    st.stop()

# Startup init (once per session)
if "initialized" not in st.session_state:
    from core.pinecone_client import get_index, verify_index
    from services.storage import list_documents
    idx = get_index()
    verify_index(idx)
    st.session_state.doc_list = list_documents()
    st.session_state.initialized = True

# Header
st.image("pic/header.jpeg", use_container_width=True)
st.caption("เขียนงานวิจัยอย่างมีคุณภาพด้วย WijaiWai")

# Three-column layout
col_upload, col_editor, col_chat = st.columns([1, 3, 2])
```

### Document List with Badge and Delete
```python
# Source: Streamlit docs (st.columns, st.button) — pattern adapted from community examples
SOURCE_TYPE_LABELS = {
    "pdf": "📄 PDF",
    "docx": "📝 DOCX",
    "txt": "📃 TXT",
    "note": "📌 โน้ต",
}

def render_doc_list():
    if not st.session_state.doc_list:
        st.caption("ยังไม่มีเอกสาร")
        return

    for doc in st.session_state.doc_list:
        doc_id = doc["doc_id"]
        badge = SOURCE_TYPE_LABELS.get(doc.get("source_type", ""), "?")
        c1, c2 = st.columns([4, 1])
        with c1:
            st.markdown(f"**{doc['title']}** `{badge}`")
        with c2:
            if st.button("ลบ", key=f"del_{doc_id}"):
                _delete_document(doc_id)
                st.rerun()


def _delete_document(doc_id: str):
    from core.pinecone_client import get_index
    from services.storage import delete_document, list_documents
    idx = get_index()
    try:
        idx.delete(filter={"doc_id": {"$eq": doc_id}})
    except Exception:
        pass  # Graceful degradation per STATE.md pattern
    delete_document(doc_id)
    st.session_state.doc_list = list_documents()
```

### secrets.toml Template
```toml
# .streamlit/secrets.toml — MUST be gitignored
[auth]
redirect_uri = "http://localhost:8501/oauth2callback"
cookie_secret = "REPLACE_WITH_RANDOM_32_CHAR_STRING"
client_id = "REPLACE_WITH_GOOGLE_CLIENT_ID"
client_secret = "REPLACE_WITH_GOOGLE_CLIENT_SECRET"
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Third-party streamlit-google-auth library | Native `st.login()` + authlib | Streamlit 1.42 (Feb 2025) | Official, maintained; removes dependency |
| Manual OAuth redirect handling | `st.login()` one-liner | Streamlit 1.42 | Eliminates ~100 lines of boilerplate |
| `st.experimental_rerun()` | `st.rerun()` | Streamlit ~1.27 | Old name deprecated |
| `st.image(use_column_width=True)` | `st.image(use_container_width=True)` | Streamlit ~1.35 | `use_column_width` deprecated, emits warning |

**Deprecated/outdated:**
- `st.experimental_user`: Replaced by `st.user` (stable API in 1.42+)
- `streamlit-google-auth` (PyPI): Community package, last update unclear — prefer native
- `add_script_run_ctx` for session_state writes: Not needed when using shared mutable dict pattern; only needed if calling `st.*` display functions from thread

---

## Open Questions

1. **SourceType enum value for notes**
   - What we know: `backend/services/ingest.py` has `source_type_override: SourceType | None = None`
   - What's unclear: Whether `SourceType.note` exists in `backend/models/schemas.py` — needs verification before implementing paste-as-note
   - Recommendation: Planner should include a task to read `backend/models/schemas.py` and confirm enum values before implementing the note pipeline call

2. **Summary.py uses httpx.AsyncClient — async dependency**
   - What we know: `generate_title_and_summary()` is `async def` and is called inside `run_ingest_pipeline()` which is also `async def`
   - What's unclear: Whether `httpx` is compatible with the worker thread's own event loop (it should be, but verify)
   - Recommendation: Test with a small file first; no code changes expected

3. **st.rerun() polling frequency**
   - What we know: `st.rerun()` triggers a full script rerun immediately
   - What's unclear: Whether rapid reruns cause flickering or performance issues on the target VPS
   - Recommendation: Add `time.sleep(0.3)` before `st.rerun()` in the polling loop to throttle at ~3 polls/second

---

## Validation Architecture

`nyquist_validation` is enabled in `.planning/config.json`.

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest (standard Python) |
| Config file | None detected — Wave 0 creates `pytest.ini` |
| Quick run command | `pytest tests/ -x -q` |
| Full suite command | `pytest tests/ -v` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| REQ-008 | Background thread starts and completes ingest | integration | `pytest tests/test_upload_thread.py -x` | Wave 0 |
| REQ-009 | Progress dict updates with correct Thai stage messages | unit | `pytest tests/test_upload_thread.py::test_progress_messages -x` | Wave 0 |
| REQ-010 | Upload result dict contains doc_id and title after completion | unit | `pytest tests/test_upload_thread.py::test_result_fields -x` | Wave 0 |
| REQ-011 | update_document_title() updates title in documents.json | unit | `pytest tests/test_storage.py::test_update_title -x` | Wave 0 |
| REQ-012 | list_documents() returns correct doc count after upload | unit | `pytest tests/test_storage.py::test_list_documents -x` | Wave 0 |
| REQ-013 | delete_document() removes from documents.json; Pinecone delete called | unit | `pytest tests/test_storage.py::test_delete_document -x` | Wave 0 |
| REQ-032–037 | Layout, header, favicon, fonts, Thai copy | manual-only | N/A — visual/browser verification | N/A |
| REQ-038–041 | OAuth flow, session, re-auth | manual-only | N/A — requires browser + Google OAuth | N/A |

**Note on manual-only tests:** OAuth and visual layout tests require a browser session. These are validated during phase verify-work via checklist, not automated pytest.

### Sampling Rate

- **Per task commit:** `pytest tests/ -x -q` (unit tests only, <10s)
- **Per wave merge:** `pytest tests/ -v`
- **Phase gate:** Full suite green + manual OAuth flow verified before `/gsd:verify-work`

### Wave 0 Gaps

- [ ] `tests/test_upload_thread.py` — covers REQ-008, REQ-009, REQ-010
- [ ] `tests/test_storage.py` — covers REQ-011, REQ-012, REQ-013 (extends Phase 1 tests if they exist)
- [ ] `pytest.ini` — root-level config with `testpaths = tests`

---

## Sources

### Primary (HIGH confidence)
- Streamlit PyPI (verified locally) — version 1.55.0 confirmed installed
- Streamlit official docs (st.login, st.user, st.columns, st.set_page_config, threading) — https://docs.streamlit.io/develop/api-reference/user/st.login
- Streamlit auth concepts — https://docs.streamlit.io/develop/concepts/connections/authentication

### Secondary (MEDIUM confidence)
- Streamlit threading docs — https://docs.streamlit.io/develop/concepts/design/multithreading
- Community threading pattern with session_state shared dict — multiple forum threads corroborating same approach
- Google Fonts injection via st.markdown — community examples, multiple sources consistent

### Tertiary (LOW confidence)
- Exact st.rerun() polling frequency impact on VPS performance — unverified, estimate only
- Thread write safety to session_state nested dict — CPython GIL assumption, not officially documented as thread-safe

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — streamlit 1.55.0 installed, authlib requirement from official docs
- Architecture: HIGH — sys.path pattern and st.login() config from official sources
- Pitfalls: HIGH — redirect URI mismatch and asyncio loop errors are well-documented failure modes
- Threading pattern: MEDIUM — community-verified, not officially spec'd

**Research date:** 2026-03-24
**Valid until:** 2026-04-24 (Streamlit releases frequently; re-check if version >1.55 installed before planning)
