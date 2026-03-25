# Requirements — Wijaiwai v1.0

**Milestone:** v1.0 — Core RAG Research Assistant
**Scoped:** 2026-03-23
**Updated:** 2026-03-24 — Architecture changed to pure Python + Streamlit on VPS

---

## Scope

### In Scope (v1.0)

All requirements below must be complete for v1.0 to ship.

### Out of Scope

- Web scraping or live internet retrieval
- Multi-user accounts (single authenticated user per session)
- Local embedding models (sentence-transformers)
- Mobile app
- Real-time collaboration
- Chat history persistence across sessions
- Batch upload (multiple files simultaneously)
- Document search/filter in sidebar
- Thai spell-check or grammar-check
- Separate FastAPI HTTP service (services imported directly by Streamlit)

---

## Requirements

### Ingest Pipeline (Services Layer)

| ID | Requirement | Priority | Status |
|----|-------------|----------|--------|
| REQ-001 | User can upload PDF, DOCX, or TXT file via Streamlit upload panel (st.file_uploader) | must | complete |
| REQ-002 | User can paste raw text as a manual note via Streamlit upload panel (st.text_area + submit) | must | complete |
| REQ-003 | Service extracts text from uploaded files using memory-efficient, OOM-safe streaming parsers (pdfminer.six for PDF, python-docx for DOCX) | must | complete |
| REQ-004 | Service sends extracted text to OpenThaiGPT (direct requests POST, "apikey" header) to generate an auto title and summary | must | complete |
| REQ-005 | Service chunks text using character-based Thai-aware chunking (~1000 chars, 150-char overlap), creates embeddings via Pinecone Inference API (multilingual-e5-large, 1024 dims), and upserts to Pinecone with full metadata schema (doc_id, title, source_type, chunk_index, chunk_total, text) | must | complete |
| REQ-006 | File size validated before parsing; files over 20 MB are rejected with a Thai-language error message | must | complete |
| REQ-007 | File type validated by extension and content; non-PDF/DOCX/TXT files rejected | must | complete |
| REQ-008 | Upload pipeline runs in a background thread (threading.Thread) so Streamlit UI stays responsive; st.progress() updates during pipeline stages | must | complete |
| REQ-009 | Upload progress shown via st.progress() and st.status() with Thai-language stage messages and percent complete | must | complete |
| REQ-010 | User sees success message with auto-generated title after upload completes | must | complete |
| REQ-011 | User can manually edit the auto-generated title; edited title saved to document record | must | complete |
| REQ-012 | Upload panel shows a scrollable list of all stored documents (title, source_type badge, upload date) | must | complete |
| REQ-013 | User can delete a document from the knowledge base (removes all Pinecone vectors by doc_id filter + removes from doc list) | must | complete |
| REQ-014 | Pinecone index created with dimension=1024 and cosine metric; startup assertion verifies index.dimension == 1024 | must | complete |
| REQ-015 | Summary stored in Pinecone metadata is truncated to ≤500 characters; full summary stored separately (JSON file keyed by doc_id) | must | complete |
| REQ-016 | Embed calls use batch upsert (up to 96 chunks per call) with tenacity exponential-backoff retry on 429 | must | complete |

### Chat Agent (Right Panel)

| ID | Requirement | Priority | Status |
|----|-------------|----------|--------|
| REQ-017 | User types a question or command in st.chat_input() (disabled/spinner shown while AI is generating) | must | pending |
| REQ-018 | Service embeds query via Pinecone Inference API, retrieves top-5 chunks, assembles augmented prompt | must | pending |
| REQ-019 | Augmented prompt + retrieved chunks sent to OpenThaiGPT via direct requests POST (NOT OpenAI SDK); "apikey" header; follows content_generator.py.example pattern | must | pending |
| REQ-020 | AI response streamed token-by-token using st.write_stream() with a Python generator | must | pending |
| REQ-021 | AI reasoning content inside `<think></think>` tags parsed before display and shown in a collapsible st.expander("ความคิด") above the chat bubble | must | pending |
| REQ-022 | Token usage (prompt_tokens, completion_tokens) displayed as muted caption below each AI response | must | pending |
| REQ-023 | Each AI response includes a Citations section listing source document titles (and source_type) drawn from retrieved chunk metadata | must | pending |
| REQ-024 | User messages displayed with st.chat_message("user"), AI responses with st.chat_message("assistant") | must | pending |
| REQ-025 | Chat history stored in st.session_state.chat_messages; persists across reruns within the session | must | pending |

### Editor Workspace (Center Panel)

| ID | Requirement | Priority | Status |
|----|-------------|----------|--------|
| REQ-026 | Center panel is a text editor workspace using st.text_area(); content stored in st.session_state.editor_content | must | pending |
| REQ-027 | Editor shows Sarabun Thai font via injected CSS (st.markdown with unsafe_allow_html) | must | pending |
| REQ-028 | User can trigger AI actions on editor content via buttons: "ขยายข้อความ", "สรุปข้อความ", "แก้ไขข้อความ" | must | pending |
| REQ-029 | AI-generated editor content is inserted into st.session_state.editor_content and editor re-renders | must | pending |
| REQ-030 | User can type a custom instruction for the AI to act on the editor content | must | pending |
| REQ-031 | AI editor actions use the same RAG pipeline (retrieve context → generate with OpenThaiGPT) | must | pending |

### UI / Branding

| ID | Requirement | Priority | Status |
|----|-------------|----------|--------|
| REQ-032 | Three-column layout with ratio 1:3:2 (upload panel : editor : chat panel) | must | complete |
| REQ-033 | Header image from /pic/header.jpeg at top of page; Thai caption below: "เขียนงานวิจัยอย่างมีคุณภาพด้วย WijaiWai" | must | complete |
| REQ-034 | Favicon set to /pic/logo.jpeg via st.set_page_config(page_icon=...) | must | complete |
| REQ-035 | Splash screen shows /pic/logo.jpeg during initial app load | must | complete |
| REQ-036 | Thai text uses 'Prompt' font; English text uses 'Montserrat' font; both injected via st.markdown CSS | must | complete |
| REQ-037 | All UI copy (labels, placeholders, buttons, errors, empty states) is in Thai language | must | complete |

### Authentication

| ID | Requirement | Priority | Status |
|----|-------------|----------|--------|
| REQ-038 | Google OAuth 2.0 authentication gate — user must log in before accessing the app | must | complete |
| REQ-039 | OAuth credentials (client_id, client_secret, cookie_secret) stored in .streamlit/secrets.toml under [auth] and [auth.google] sections; never hardcoded | must | complete |
| REQ-040 | Localhost dev: Client URI http://localhost:8501, callback http://localhost:8501/oauth2callback (Streamlit st.login() hardcodes this path) | must | complete |
| REQ-041 | Authenticated user session stored in st.session_state; re-auth required on session expiry | must | complete |

### Infrastructure / Cross-Cutting

| ID | Requirement | Priority | Status |
|----|-------------|----------|--------|
| REQ-042 | All API keys loaded from .env via python-dotenv; .env in .gitignore; .env.example at project root | must | complete |
| REQ-043 | App runs as single process: `streamlit run app.py` on VPS (2 vCPU, 8 GB RAM) | must | pending |
| REQ-044 | PDF parsing uses pdfminer.six extract_pages() generator (page-by-page, never full file in memory); DOCX uses python-docx paragraph iteration | must | complete |

---

## Requirements → Feature Mapping

| Feature Area | REQ IDs |
|--------------|---------|
| Ingest Pipeline | REQ-001 through REQ-016 |
| Chat Agent | REQ-017 through REQ-025 |
| Editor Workspace | REQ-026 through REQ-031 |
| UI / Branding | REQ-032 through REQ-037 |
| Authentication | REQ-038 through REQ-041 |
| Infrastructure | REQ-042 through REQ-044 |

---

*Requirements for Wijaiwai v1.0 — Thai RAG Research Assistant*
*Created: 2026-03-23 | Updated: 2026-03-24 (Streamlit/VPS architecture)*
