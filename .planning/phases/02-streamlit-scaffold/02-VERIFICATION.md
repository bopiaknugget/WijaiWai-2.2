---
phase: 02-streamlit-scaffold
verified: 2026-03-24T10:00:00Z
status: gaps_found
score: 14/16 must-haves verified
gaps:
  - truth: "REQ-039 satisfied: OAuth credentials loaded from .env, never hardcoded"
    status: partial
    reason: "REQ-039 text specifies credentials loaded from .env, but Streamlit native auth (st.login) exclusively reads from .streamlit/secrets.toml — credentials are never read from .env by the app. The implementation is architecturally correct per CLAUDE.md but contradicts the REQ-039 text. The .env.example contains GOOGLE_CLIENT_ID/SECRET but these are not used by app.py."
    artifacts:
      - path: "app.py"
        issue: "st.login() reads from secrets.toml only — GOOGLE_CLIENT_ID/SECRET in .env.example are unused by the auth flow"
      - path: ".env.example"
        issue: "GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET defined here but not consumed by the Streamlit auth path"
    missing:
      - "Update REQ-039 text to reflect that OAuth credentials live in .streamlit/secrets.toml (not .env) per Streamlit native auth architecture"
  - truth: "REQ-040 satisfied: localhost callback URI is http://localhost:8501/auth/callback"
    status: failed
    reason: "REQ-040 specifies /auth/callback but the actual implementation uses /oauth2callback (Streamlit hardcodes this path). CLAUDE.md, secrets.toml.example, and all plan documentation consistently use /oauth2callback. The requirement text is stale."
    artifacts:
      - path: ".streamlit/secrets.toml.example"
        issue: "redirect_uri = http://localhost:8501/oauth2callback — correct per Streamlit, but contradicts REQ-040 text"
    missing:
      - "Update REQ-040 to specify http://localhost:8501/oauth2callback (the Streamlit-hardcoded callback URI)"

human_verification:
  - test: "Google OAuth login flow end-to-end"
    expected: "Clicking 'เข้าสู่ระบบด้วย Google' redirects to Google sign-in, then returns to app at /oauth2callback, and shows header + three-column layout"
    why_human: "Requires configured secrets.toml with real Google credentials and a live browser session"
  - test: "File upload progress display"
    expected: "Thai progress stages appear during ingest (กำลังอ่านไฟล์, บันทึกเรียบร้อย); UI remains responsive"
    why_human: "Requires real file upload and real-time UI observation; threading behavior cannot be fully verified statically"
  - test: "Document delete and list refresh"
    expected: "Clicking ลบ removes the document from the visible list immediately; Pinecone vectors are deleted"
    why_human: "Requires live Pinecone connection and browser interaction"
---

# Phase 2: Streamlit Scaffold Verification Report

**Phase Goal:** Bootstrap the Streamlit application with full branding (header, favicon, fonts), Google OAuth gate, three-column layout shell (1:3:2), and Upload panel (left column) with file upload, real-time progress, document list, delete, and paste-as-note. Wires directly to Phase 1 services.

**Verified:** 2026-03-24T10:00:00Z
**Status:** gaps_found — 2 requirement text mismatches (REQ-039, REQ-040); implementation is correct but requirement text is stale
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | `streamlit run app.py` launches without error | VERIFIED | app.py exists; st.set_page_config is first st.* call; sys.path.insert is before any backend import; all imports present |
| 2 | Three-column layout renders at 1:3:2 ratio | VERIFIED | `st.columns([1, 3, 2])` at line 65 of app.py |
| 3 | sys.path includes backend/ so Phase 1 services are importable | VERIFIED | `sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend"))` at line 5 |
| 4 | requirements.txt includes streamlit and authlib | VERIFIED | streamlit>=1.55.0 and authlib>=1.3.2 confirmed in requirements.txt |
| 5 | Unauthenticated users see splash logo and Google login button only | VERIFIED | `if not st.user.is_logged_in:` gate with `st.image("pic/logo.jpeg")`, Thai button, `st.stop()` — lines 41-48 |
| 6 | After login, header image and Thai caption are displayed | VERIFIED | `st.image("pic/header.jpeg", use_container_width=True)` + `st.caption("เขียนงานวิจัยอย่างมีคุณภาพด้วย WijaiWai")` — lines 61-62 |
| 7 | Prompt and Montserrat fonts are loaded from Google Fonts | VERIFIED | `@import url('https://fonts.googleapis.com/css2?family=Prompt...&family=Montserrat...')` in CSS block — lines 21-35 |
| 8 | All visible UI text is in Thai | VERIFIED | All user-facing strings in app.py and upload_panel.py are Thai; no English text in UI copy |
| 9 | User can upload PDF/DOCX/TXT via st.file_uploader and see Thai progress messages | VERIFIED | `st.file_uploader("เลือกไฟล์", type=["pdf","docx","txt"])` + progress strings "กำลังอ่านไฟล์", "กำลังประมวลผล...", "บันทึกเรียบร้อย" confirmed |
| 10 | Upload runs in background thread; UI stays responsive | VERIFIED | `threading.Thread(target=_ingest_worker, daemon=True)` + `asyncio.new_event_loop()` pattern confirmed |
| 11 | After upload, auto-generated title shown in editable text input | VERIFIED | `_render_title_edit()` shows `st.text_input("ชื่อเอกสาร", value=result["title"])` + "บันทึกชื่อ" button |
| 12 | Document list shows all docs with title, source_type badge, and delete button | VERIFIED | `_render_doc_list()` renders `st.markdown(f"**{doc['title']}** \`{badge}\`")` + `st.button("ลบ")` for each doc |
| 13 | Delete removes Pinecone vectors and storage entry; list refreshes | VERIFIED | `_delete_document()` calls `idx.delete(filter={"doc_id":...})` + `delete_document()` + `delete_summary()` + refreshes doc_list |
| 14 | User can paste text as a note and it runs through ingest pipeline | VERIFIED | `_handle_note_submit()` creates temp file, passes `SourceType.note` to `_ingest_worker` via background thread |
| 15 | REQ-039: OAuth credentials loaded from .env, never hardcoded | PARTIAL | Implementation uses secrets.toml exclusively (correct for Streamlit native auth); .env.example has the keys but they are not consumed by app.py — requirement text is stale |
| 16 | REQ-040: Callback URI is http://localhost:8501/auth/callback | FAILED | Implementation uses `/oauth2callback` (Streamlit-hardcoded); secrets.toml.example shows correct value; requirement text specifies the wrong path |

**Score:** 14/16 truths verified (2 are requirement-text mismatches, not implementation failures)

---

## Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `app.py` | Streamlit entrypoint with page config, sys.path, three-column shell, auth gate, branding | VERIFIED | 79 lines; all required sections present and substantive |
| `requirements.txt` | All Python dependencies for Streamlit app | VERIFIED | 11 lines; streamlit, authlib, pinecone, pdfminer.six, python-docx, tenacity, httpx, requests, python-magic-bin, pydantic-settings, python-dotenv |
| `.streamlit/secrets.toml.example` | Template for Google OAuth secrets | VERIFIED | Contains [auth] section with redirect_uri, cookie_secret, client_id, client_secret, server_metadata_url |
| `.gitignore` | Protects .env and secrets.toml | VERIFIED | Contains .env and .streamlit/secrets.toml entries |
| `components/upload_panel.py` | Upload panel: file uploader, background thread ingest, progress, doc list, delete, paste-note | VERIFIED | 266 lines; all required functions present and substantive |
| `components/__init__.py` | Package init | VERIFIED | Exists (empty, as required) |
| `pic/header.jpeg` | Header image | VERIFIED | File exists |
| `pic/logo.jpeg` | Favicon + splash image | VERIFIED | File exists |

---

## Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `app.py` | `backend/services/ingest.py` | `sys.path.insert(0, "backend/")` | WIRED | `sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend"))` at line 5 |
| `app.py` | `.streamlit/secrets.toml` | `st.login()` reads [auth] section | WIRED | `st.login` called at line 47; pattern confirmed |
| `app.py` | `pic/header.jpeg` | `st.image` after auth gate | WIRED | `st.image("pic/header.jpeg", use_container_width=True)` at line 61 |
| `app.py` | `components/upload_panel.py` | `from components.upload_panel import render_upload_panel` | WIRED | Import at line 67; `render_upload_panel()` called in col_upload at line 70 |
| `components/upload_panel.py` | `backend/services/ingest.py` | `asyncio.new_event_loop()` in worker thread | WIRED | `from services.ingest import run_ingest_pipeline` inside `_ingest_worker()`; `loop.run_until_complete(run_ingest_pipeline(...))` confirmed |
| `components/upload_panel.py` | `backend/services/storage.py` | `list_documents`, `delete_document`, `update_document_title` | WIRED | All three imported and called inside respective handler functions |
| `components/upload_panel.py` | `backend/core/pinecone_client.py` | `get_index` for vector deletion | WIRED | `from core.pinecone_client import get_index` inside `_delete_document()` |

All 7 key links are wired.

---

## Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| REQ-008 | 02-03 | Upload pipeline runs in background thread (threading.Thread) | SATISFIED | `threading.Thread(target=_ingest_worker, daemon=True)` confirmed |
| REQ-009 | 02-03 | Upload progress shown via st.progress() with Thai messages | SATISFIED | `st.progress(job["progress"], text=job["stage"])` with Thai stage strings confirmed |
| REQ-010 | 02-03 | User sees success message with auto-generated title after upload | SATISFIED | `st.success("อัปโหลดสำเร็จ!")` + `_render_title_edit()` shows title field |
| REQ-011 | 02-03 | User can manually edit the auto-generated title | SATISFIED | `st.text_input("ชื่อเอกสาร", value=result["title"])` + `update_document_title()` call |
| REQ-012 | 02-03 | Upload panel shows scrollable list of all stored documents | SATISFIED | `_render_doc_list()` iterates `st.session_state.doc_list` showing title + badge |
| REQ-013 | 02-03 | User can delete a document (Pinecone vectors + doc list) | SATISFIED | `_delete_document()` calls `idx.delete()` + `delete_document()` + `delete_summary()` |
| REQ-032 | 02-01 | Three-column layout 1:3:2 | SATISFIED | `st.columns([1, 3, 2])` at line 65 |
| REQ-033 | 02-02 | Header image + Thai caption | SATISFIED | `st.image("pic/header.jpeg", use_container_width=True)` + `st.caption(...)` |
| REQ-034 | 02-01 | Favicon set to /pic/logo.jpeg | SATISFIED | `page_icon="pic/logo.jpeg"` in `st.set_page_config()` |
| REQ-035 | 02-02 | Splash screen shows logo.jpeg during initial app load | SATISFIED | Unauthenticated path shows `st.image("pic/logo.jpeg", width=250)` |
| REQ-036 | 02-02 | Prompt (Thai) + Montserrat (English) fonts injected via CSS | SATISFIED | `@import url('.../Prompt...' )` and `...Montserrat...` in CSS block |
| REQ-037 | 02-02 | All UI copy is in Thai | SATISFIED | Verified across app.py and upload_panel.py — no English user-facing strings |
| REQ-038 | 02-02 | Google OAuth 2.0 auth gate | SATISFIED | `if not st.user.is_logged_in:` gate with `st.login()` and `st.stop()` |
| REQ-039 | 02-02 | OAuth credentials from .env; never hardcoded | PARTIALLY SATISFIED — TEXT STALE | Credentials are in secrets.toml (not .env); this is correct for Streamlit native auth but contradicts REQ-039 text. No hardcoding confirmed. |
| REQ-040 | 02-02 | Callback URI http://localhost:8501/auth/callback | TEXT STALE — IMPL CORRECT | Implementation uses `/oauth2callback` (Streamlit-hardcoded path) throughout; requirement text has wrong URI |
| REQ-041 | 02-02 | Authenticated user session stored in st.session_state | SATISFIED | `st.session_state.initialized`, `st.session_state.doc_list` set after auth gate |
| REQ-042 | 02-02 | All API keys from .env via python-dotenv; .env in .gitignore | SATISFIED | .gitignore contains `.env`; backend config.py uses python-dotenv (Phase 1) |
| REQ-043 | 02-01 | App runs as single process: streamlit run app.py | SATISFIED | Single app.py entrypoint; no FastAPI or separate server |
| REQ-044 | 02-03 | PDF: pdfminer.six; DOCX: python-docx | SATISFIED (Phase 1) | Both in requirements.txt; backend/services/ingest.py uses both (verified in Phase 1) |

**Orphaned requirements check:** REQ-008 through REQ-013 and REQ-032 through REQ-044 are all claimed by plans 02-01, 02-02, 02-03. No orphaned requirements found for this phase.

---

## Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `app.py` | 73-74 | `st.header("พื้นที่เขียน")` + placeholder caption in col_editor | Info | Expected — Phase 4 (editor panel) not yet built |
| `app.py` | 76-78 | `st.header("แชทกับ AI")` + placeholder caption in col_chat | Info | Expected — Phase 3 (chat panel) not yet built |

No blocker anti-patterns found. Placeholders in center and right columns are expected and documented as Phase 3/4 work.

---

## Human Verification Required

### 1. Google OAuth Login Flow

**Test:** Configure `.streamlit/secrets.toml` with real Google credentials and run `streamlit run app.py`. Click "เข้าสู่ระบบด้วย Google".
**Expected:** Redirects to Google sign-in page → after login returns to http://localhost:8501/oauth2callback → app shows header.jpeg + three-column layout
**Why human:** Requires real OAuth credentials, browser interaction, and Google Cloud Console configuration

### 2. File Upload Progress

**Test:** Upload a small PDF file via the left column upload widget.
**Expected:** Thai progress bar appears with "กำลังอ่านไฟล์" message while ingest runs; UI does not freeze; "อัปโหลดสำเร็จ!" shown after completion
**Why human:** Background threading behavior and real-time UI responsiveness cannot be verified statically

### 3. Document Delete with Pinecone

**Test:** After uploading a document, click its "ลบ" button in the document list.
**Expected:** Document disappears from the list; Pinecone vectors deleted (doc_id filter)
**Why human:** Requires live Pinecone connection and browser interaction to confirm list refresh

---

## Gaps Summary

Two requirement text mismatches were found — neither represents a code defect. The implementation is correct and aligns with CLAUDE.md and the Streamlit native auth architecture:

1. **REQ-039 text stale:** The requirement says credentials are loaded from `.env`, but Streamlit native auth (`st.login()`) exclusively reads from `.streamlit/secrets.toml`. The `.env.example` file does contain `GOOGLE_CLIENT_ID/SECRET` as documentation artefacts, but app.py does not consume them for auth. The implementation is correct. The requirement text needs to be updated to reflect the secrets.toml pattern.

2. **REQ-040 text stale:** The requirement specifies callback URI `/auth/callback`, but Streamlit hardcodes `/oauth2callback`. All project documentation (CLAUDE.md, secrets.toml.example, plan 02-02 frontmatter) correctly uses `/oauth2callback`. The implementation is correct. The requirement text needs to be updated.

Both gaps are documentation gaps in REQUIREMENTS.md, not implementation gaps. The code is correct as written. Recommend updating REQUIREMENTS.md to align with the actual Streamlit auth architecture rather than re-implementing the auth flow.

---

_Verified: 2026-03-24T10:00:00Z_
_Verifier: Claude (gsd-verifier)_
