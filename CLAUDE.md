# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

---

# Primary rules : Global Agent Directives

## 1. CLI Execution Safety (CRITICAL)
- **NO Path Resolution Bypass:** NEVER use compound commands containing `cd` combined with output redirection.
- ❌ BAD: `cd api && echo "code" > agent.js`
- ✅ GOOD: `echo "code" > api/agent.js`
- Always execute commands directly on the target using relative or absolute paths to prevent manual approval interruptions.

## 2. Always use `claude --dangerously-skip-permissions` for all sessions.

## 3. If Claude Code token limit reaches 95%, stop working and ask what to do next.

## 4. OpenThaiGPT API rate limits
- 5 requests per second
- 200 requests per minute

## 5. Before checking information from website (if additional information for implementing/testing modules required), check knowledge in documents context-hub-knowledge/docs first. Information files will be named API-name_doc.md
    Ex: Information about pinecone API → pinecone_doc.md

## 6. openThaiGPT and pinecone API keys are in .env.example — use EXACT values

## 7. Use content_generator.py.example as reference for calling OpenThaiGPT API and generating content

## 8. On all /gsd commands, use this guide as primary rule

## 9. If you stuck to do any job many times, stop re-trying and provide me information

---

# Project: Wijaiwai

Thai RAG research assistant. Users upload documents (PDF, DOCX, TXT) or paste notes → knowledge base → AI chat answers questions grounded in those documents. Center panel is a text editor workspace where the AI can insert/edit content directly.

**Stack:** Pure Python — Streamlit UI + service layer (ingest, RAG, summary, storage) + Pinecone + OpenThaiGPT.

**Deployment:** Single VPS (2 vCPU, 8 GB RAM, 100 GB NVMe, 8 TB bandwidth). Run with `streamlit run app.py`.

---

# UI Specification (LOCKED)

## Layout
- **Column ratio:** 1 : 3 : 2 (Left upload panel : Center editor : Right chat panel)
- **Header:** Image from `/pic/header.jpeg` at top of page; caption below: `"เขียนงานวิจัยอย่างมีคุณภาพด้วย WijaiWai"`

## Branding
- **Favicon:** `/pic/logo.jpeg`
- **Splash screen:** Show `/pic/logo.jpeg` during initial app load

## Typography
- **Thai text:** `'Prompt'` font (Google Fonts)
- **English text:** `'Montserrat'` font (Google Fonts)
- Inject via `st.markdown()` with `unsafe_allow_html=True`

## Authentication
- **Provider:** Google OAuth 2.0 via Streamlit native `st.login()` (requires `authlib>=1.3.2`)
- **Credentials:** stored in `.streamlit/secrets.toml` (Streamlit reads from here, NOT `.env`)
  ```toml
  [auth]
  redirect_uri = "http://localhost:8501/oauth2callback"
  cookie_secret = "<random-secret>"

  [auth.google]
  client_id = "<YOUR_GOOGLE_CLIENT_ID>"
  client_secret = "<YOUR_GOOGLE_CLIENT_SECRET>"
  ```
- **CRITICAL:** Redirect URI is `/oauth2callback` (hardcoded by Streamlit) — NOT `/auth/callback`
- Register `http://localhost:8501/oauth2callback` in Google Cloud Console
- All pages protected — user must be authenticated to access the app
- Auth session stored in `st.session_state` via `st.experimental_user`
- Status: Development/Testing (localhost only for now)

## Services Import
- `app.py` uses `sys.path.insert(0, "backend/")` to import Phase 1 services directly
- No file movement needed — backend/ structure stays as-is
- `run_ingest_pipeline()` is `async def` — background thread must use `asyncio.new_event_loop()` + `loop.run_until_complete()`, NOT `asyncio.run()`

---

# Running the App

```bash
# Install dependencies
pip install -r requirements.txt

# Copy and fill env vars
cp .env.example .env

# Run
streamlit run app.py --server.port 8501 --server.address 0.0.0.0
```

---

# Architecture

Single Streamlit app with three-column layout. Services are imported directly (no HTTP layer between UI and backend). All session state managed via `st.session_state`.

```
app.py                    # Streamlit entry point — auth gate + three-column layout shell
core/
  config.py               # Settings loaded from .env (python-dotenv)
  pinecone_client.py      # Pinecone singleton — initialized once at startup
  auth.py                 # Google OAuth flow (login, callback, session check)
services/
  ingest.py               # PDF/DOCX/TXT parse → chunk → embed → Pinecone upsert
  summary.py              # OpenThaiGPT title + summary generation
  rag.py                  # RAG query: embed → Pinecone search → stream OpenThaiGPT
  storage.py              # summaries.json persistence (doc metadata)
models/
  schemas.py              # Pydantic request/response models
components/
  upload_panel.py         # Left column: file upload, progress, doc list, paste-note form
  editor_panel.py         # Center column: text editor workspace (st.text_area + AI actions)
  chat_panel.py           # Right column: chat input, message history, citations
pic/
  header.jpeg             # Header image
  logo.jpeg               # Favicon + splash screen
.env.example              # All credentials (Pinecone, OpenThaiGPT, Google OAuth)
requirements.txt
```

## Key Data Flow Patterns

**Upload:** `st.file_uploader()` → call `run_ingest_pipeline()` directly → `st.progress()` updates during pipeline stages → on success, show title in editable `st.text_input()`.

**Chat RAG:** `st.chat_input()` → call `rag.stream_answer()` → `st.write_stream()` streams tokens → citations + think-tag content displayed after stream completes.

**Editor ↔ AI:** User selects an action (button) with editor text → AI generates response → result inserted into `st.session_state.editor_content` → editor `st.text_area()` re-renders with new content.

---

# Hard Constraints

| Constraint | Correct Approach |
|------------|-----------------|
| **No OpenAI SDK** | Use `requests` (sync) — direct POST to OpenThaiGPT URL with `"apikey": key` header — follow content_generator.py.example exactly |
| **No pypdf for large files** | Use `pdfminer.six` `extract_pages()` generator (page-by-page, OOM-safe) |
| **No local embedding models** | Use Pinecone Inference API (`multilingual-e5-large`) — `index.upsert_records()` or `pc.inference.embed()` |
| **No full PDF read into memory** | Stream file bytes to `extract_pages()` — never load full file before parsing |
| **No st.experimental_rerun loops** | Use `st.rerun()` (Streamlit ≥1.27) sparingly; prefer `st.write_stream()` for streaming output |
| **No separate FastAPI process** | All logic is imported Python modules — no HTTP layer between Streamlit and services |

---

# Pinecone

- Index name: `wijaiwai`, model: `multilingual-e5-large`, dimension: 1024, metric: cosine
- Index verified at startup — raises `ValueError` if dimension ≠ 1024
- Delete a document's vectors: `index.delete(filter={"doc_id": {"$eq": doc_id}})`
- Chunk text is stored in metadata (`text` field) — original files are NOT persisted on disk
- `VectorMetadata` fields: `doc_id`, `title`, `summary` (≤500 chars), `source_type`, `chunk_index`, `chunk_total`, `text`

---

# Streamlit State Management

All cross-component state lives in `st.session_state`. Key keys:

| Key | Type | Purpose |
|-----|------|---------|
| `doc_list` | list[dict] | All stored documents (title, doc_id, source_type) |
| `chat_messages` | list[dict] | Chat history [{role, content, citations, think}] |
| `editor_content` | str | Current editor workspace text |
| `upload_progress` | dict | {stage, percent, message} during active upload |

---

# Streaming Chat (Streamlit)

Use `st.write_stream()` with a Python generator that yields tokens from OpenThaiGPT.
Parse `<think>...</think>` tags from the stream before yielding to the UI.
Emit citations after the stream generator completes.

---

# Chunk / Config Defaults

- `CHUNK_SIZE = 1000` characters
- `CHUNK_OVERLAP = 150` characters
- `MAX_FILE_SIZE_MB = 20`
