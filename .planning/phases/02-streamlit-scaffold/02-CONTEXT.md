# Phase 2: streamlit-scaffold - Context

**Gathered:** 2026-03-24
**Status:** Ready for planning

<domain>
## Phase Boundary

Bootstrap the Streamlit application: full branding (header image, favicon, fonts, splash screen), Google OAuth 2.0 authentication gate, three-column layout shell (1:3:2 ratio), and Upload panel (left column) with file upload, real-time progress display, document list, delete, and paste-as-note. All wired directly to Phase 1 services (no HTTP layer).

</domain>

<decisions>
## Implementation Decisions

### Layout
- Three-column ratio: **1 : 3 : 2** (left upload panel : center editor placeholder : right chat placeholder)
- Center and right columns are placeholder shells in this phase — filled in Phases 3 and 4

### Header & Branding
- Header image: `/pic/header.jpeg` — displayed at top of page after login
- Caption below header: `"เขียนงานวิจัยอย่างมีคุณภาพด้วย WijaiWai"`
- Favicon: `/pic/logo.jpeg` — set via `st.set_page_config(page_icon="pic/logo.jpeg")`
- Splash screen: show `/pic/logo.jpeg` during initial app load (before auth check completes)

### Typography
- Thai text: **'Prompt'** font (Google Fonts)
- English text: **'Montserrat'** font (Google Fonts)
- Injected via `st.markdown()` with `unsafe_allow_html=True` — applied globally to the app

### Authentication
- Provider: **Google OAuth 2.0**
- All pages protected — unauthenticated users see login page only
- Credentials in `.streamlit/secrets.toml` — st.login() reads from here, NOT from .env
- Dev environment: Client URI `http://localhost:8501`, Callback `http://localhost:8501/oauth2callback` (Streamlit hardcodes this path)
- Auth session stored in `st.session_state` — re-auth on session expiry
- Status: Development/Testing (localhost only)

### Upload Panel (Left Column)
- `st.file_uploader()` accepts PDF, DOCX, TXT
- Pipeline runs in `threading.Thread` — UI stays responsive during ingest
- Progress via `st.progress()` + `st.status()` with Thai stage messages:
  - "กำลังอ่านไฟล์" (10%)
  - "กำลังแบ่งข้อความ" (40%)
  - "กำลังสร้าง embeddings" (70%)
  - "บันทึกเรียบร้อย" (100%)
- After upload success: auto-generated title shown in `st.text_input()` — user edits then confirms
- Confirmed title saved back via `storage.update_title(doc_id, new_title)`

### Document List
- Scrollable list of all stored docs loaded from `storage.load_documents()` at app start into `st.session_state.doc_list`
- Each item shows: title + source_type badge (PDF / DOCX / TXT / NOTE) + delete button
- Delete: confirmation via `st.button()` → removes Pinecone vectors + doc from storage → refreshes list

### Paste-as-Note
- `st.text_area()` + submit button in upload panel
- Submits to `run_ingest_pipeline()` with `source_type="note"`
- Same progress + title-edit flow as file upload

### Claude's Discretion
- Exact CSS for font injection and badge styling
- Splash screen implementation approach (st.spinner vs custom)
- Threading pattern for background upload (Thread vs concurrent.futures)

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### API & Services
- `CLAUDE.md` — UI spec (layout ratio, fonts, auth, branding), hard constraints, API call pattern
- `content_generator.py.example` — Reference implementation for OpenThaiGPT API calls
- `.env.example` — All credentials (Pinecone, OpenThaiGPT, Google OAuth)

### Existing Services (Phase 1 — reuse directly)
- `backend/services/ingest.py` — `run_ingest_pipeline(file_path, filename, file_size)` → returns `{doc_id, title}`
- `backend/services/storage.py` — `store_document()`, `load_documents()`, `delete_document()`
- `backend/core/config.py` — Settings/env var loading pattern to follow
- `backend/core/pinecone_client.py` — Pinecone singleton pattern to follow

### Requirements
- `.planning/REQUIREMENTS.md` — REQ-008 through REQ-013 (upload), REQ-032 through REQ-044 (UI/auth/infra)

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `backend/services/ingest.py`: `run_ingest_pipeline()` — callable directly from Streamlit after path adjustment
- `backend/services/storage.py`: JSON persistence layer — doc list management
- `backend/services/summary.py`: OpenThaiGPT call pattern with correct `"apikey"` header and `"/model"` model
- `backend/core/config.py`: Pydantic Settings pattern — extend with `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`
- `backend/core/pinecone_client.py`: Singleton init pattern to reuse

### Established Patterns
- Thai stage messages already defined in `backend/routers/upload.py` — reuse the same strings
- `job_store` dict pattern for tracking upload state — adapt to `st.session_state`
- `"apikey"` header + `"/model"` model name for OpenThaiGPT — locked in content_generator.py.example

### Integration Points
- Services live in `backend/` — Streamlit `app.py` will need Python path setup or services moved to root-level
- `st.session_state.doc_list` is the source of truth for the document list across all panels
- `st.session_state` auth keys: `authenticated`, `user_email`, `access_token`

</code_context>

<specifics>
## Specific Ideas

- Column ratio 1:3:2 is exact — not approximate
- Fonts: Prompt for Thai, Montserrat for English — both from Google Fonts
- Header image path: `pic/header.jpeg` (relative to app root)
- Logo path: `pic/logo.jpeg` (relative to app root)
- OAuth is for development/testing on localhost only at this stage
- Google OAuth credentials are in `.env.example` — use exact values

</specifics>

<deferred>
## Deferred Ideas

- VPS deployment config (systemd service) — Phase 5
- Export to DOCX/PDF from editor — out of scope v1.0
- Production OAuth redirect URI (non-localhost) — Phase 5

</deferred>

---

*Phase: 02-streamlit-scaffold*
*Context gathered: 2026-03-24*
