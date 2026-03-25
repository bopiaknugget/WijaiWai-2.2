---
gsd_state_version: 1.0
milestone: v1.0
milestone_name: milestone
status: unknown
stopped_at: Completed 10-auto-citation/10-01-PLAN.md
last_updated: "2026-03-25T06:03:01.379Z"
progress:
  total_phases: 3
  completed_phases: 1
  total_plans: 3
  completed_plans: 3
---

# State — Wijaiwai

**Milestone:** v1.0 — Core RAG Research Assistant
**Updated:** 2026-03-25 (04-03 complete — Right-click bubble; Phase 4 fully complete)

---

## Current Position

Phase: 10 (auto-citation) — EXECUTING
Plan: 1 of 1

## Project Context

**What:** Offline RAG-based AI research assistant for Thai researchers. Users upload documents → ask questions → get grounded Thai-language responses. Three-column Streamlit UI: Upload panel (left) | Editor workspace (center) | Chat panel (right).

**Stack:**

- UI: Streamlit (pure Python) — three-column layout, st.write_stream for chat, st.text_area for editor
- Services: pdfminer.six, python-docx, Pinecone SDK v5, requests (sync HTTP)
- AI: OpenThaiGPT via direct requests POST — "apikey" header, "/model" model name
- Vectors: Pinecone Inference API, multilingual-e5-large, 1024 dims, cosine
- Deployment: VPS (2 vCPU, 8 GB RAM, 100 GB NVMe) — `streamlit run app.py`

**Constraints that must never be violated:**

- requests (sync) for OpenThaiGPT — NOT openai SDK; use "apikey" header NOT Bearer
- Pinecone Inference API only for embeddings — no local models
- pdfminer.six for PDF parsing — NOT pypdf (OOM risk)
- All keys in .env, never committed
- Pure Python only — no JavaScript frontend

---

## Key Decisions

| Decision | Rationale |
|----------|-----------|
| pdfminer.six (not pypdf) | OOM safety on Render Free 512 MB; page-by-page generator |
| Character-based Thai chunking (~1000 chars, 150-char overlap) | Thai has no spaces; token-based splitters break mid-word |
| Pinecone Inference API (multilingual-e5-large, 1024 dims) | No local model RAM overhead; Thai-optimized embeddings |
| Direct FastAPI SSE from browser | Bypass Vercel 10s serverless timeout |
| BackgroundTask + SSE progress for upload | Upload + embedding pipeline takes 15-60s; must not block |
| Summary truncated to ≤500 chars in Pinecone metadata | 40 KB Pinecone metadata limit; full summary in summaries.json |
| Tiptap v3 (not v2) | v2 EOL; v3 uses Floating UI (stable) instead of tippy.js (SSR issues) |
| Zustand for cross-panel state | editorRef + pendingInsertion must be accessible from both editor and chat panel |
| OpenThaiGPT think-tag parsing on backend | Split tags across SSE chunks are unreliable to parse client-side |
| create_index_for_model for Pinecone (01-01) | Auto-wires 1024-dim spec from multilingual-e5-large; prevents dimension mismatch pitfall |
| verify_index() startup assertion (01-01) | Fails fast before accepting uploads if index has wrong dimension |
| CORS_ORIGINS as comma-separated env var (01-01) | Supports multiple origins without code changes |
| python-magic-bin on Windows (01-02) | python-magic alone fails on Windows; -bin bundles libmagic.dll |
| Thai separator priority list ending with "" fallback (01-02) | Ensures chunking always produces output for any text; no mid-word cuts if separator available |
| 38KB pre-upsert metadata assertion (01-02) | Conservative margin below Pinecone's 40KB limit; prevents silent upsert failures |
| store_document() called in run_ingest_pipeline() (01-02) | Critical: populates documents.json so GET /api/documents and DELETE endpoints work after upload |
| In-memory job_store dict for upload progress (01-03) | Single-user tool on uvicorn --workers 1; no Redis needed for SSE job tracking |
| Note endpoint runs ingest pipeline synchronously (01-03) | Notes are small text; no BackgroundTask overhead needed |
| Graceful Pinecone delete degradation (01-03) | Local cleanup proceeds even on vector deletion failure; prevents orphaned records |
| sys.path.insert(0, abspath backend/) in app.py (02-01) | No file movement needed; preserves Phase 1 git history; abspath(__file__) resolves correctly regardless of CWD |
| st.set_page_config() as absolute first st.* call (02-01) | Prevents StreamlitAPIException; file structure enforces ordering |
| python-magic-bin in requirements.txt (02-01) | Windows VPS compatibility — bundles libmagic.dll unlike python-magic alone |
| secrets.toml.example uses /oauth2callback (02-01) | Streamlit native auth hardcodes this path; /auth/callback causes redirect_uri_mismatch |
| Font injection before auth gate (02-02) | Splash/login screen also uses Prompt/Montserrat; inject CSS as first operation after set_page_config |
| Session init after auth gate with "initialized" guard (02-02) | Pinecone verify + list_documents run exactly once per authenticated session; no duplicate startup cost |
| st.login() reads secrets.toml exclusively for OAuth (02-02) | Streamlit native auth ignores .env; credentials must be in .streamlit/secrets.toml [auth] section |
| Late imports inside _ingest_worker() in upload_panel.py (02-03) | Prevents Pinecone SDK initialization at module load time; avoids import-time side effects in Streamlit components |
| time.sleep(0.3) before st.rerun() in progress poller (02-03) | Throttles Streamlit rerun rate; prevents CPU spin and excessive reruns during background ingest |
| Job dict initialized before thread start in upload_panel.py (02-03) | Guarantees key exists in session_state before polling begins; prevents KeyError race condition |
| Late import of stream_answer inside render_chat_panel() (03-02) | Prevents Pinecone SDK initialization at module load time; matches upload_panel.py component pattern |
| st.empty() placeholder before st.chat_message("assistant") (03-02) | Allows think-tag expander to render above response after st.write_stream() completes and state dict is populated |
| chat_generating flag disables st.chat_input during generation (03-02) | Prevents duplicate submissions while AI is streaming; cleared immediately after stream completes |
| Staging key _editor_pending for post-stream writes (04-01) | Streamlit forbids writing widget-bound session_state key after widget instantiation; staging key consumed before text_area renders |
| Late import of stream_answer inside render_editor_panel() (04-01) | Prevents Pinecone SDK init at module load time; matches upload_panel.py and chat_panel.py component pattern |
| _editor_pending staging key also used in chat_panel.py Tab 2 (04-02) | Direct write to editor_content from Tab 2 submit handler raises StreamlitAPIException; _editor_pending is consumed in render_editor_panel() before text_area widget instantiation |
| st.tabs(key='chat_mode_tabs') in chat_panel.py (04-02) | key parameter persists active tab across reruns; without it, st.rerun() after Tab 2 submit resets to Tab 1 |
| declare_component("right_click_editor") replaces st.text_area in editor_panel.py (04-03) | JS component needed for contextmenu intercept; native st.text_area has no right-click event API |
| cmd_id deduplication on bubble submit (04-03) | Streamlit custom components re-send last value on every rerun; without dedup, one bubble confirm fires AI handler on every subsequent rerun |
| write_epoch prop for JS ↔ Python sync (04-03) | Prevents stale Streamlit re-render from overwriting editor mid-typing; JS only applies incoming content when epoch increments |
| AI bubble result shown in review panel, not applied immediately (04-03) | Prevents accidental destructive edits from stray right-clicks; user must click "ยืนยันการแก้ไข" to apply |
| _inhibit_sync flag on bubble confirm (04-03) | Discards stale JS sync echo that arrives after Python-side pending write; prevents echo loop |
| _toolbar_mode flag dispatches inline panel (07-01) | None/import/export/save_as/load; collapsing to None after action keeps UI clean without navigation |
| _save_filename slug persists in session state (07-01) | Enables direct Save overwrite without re-showing Save As dialog on subsequent saves |
| st.tabs (not st.radio) for editor mode switching (08-01) | key parameter persists active tab across reruns; without it, st.rerun() after template generation resets to Tab 1 |
| Template result appends (not replaces) editor content (08-01) | Append semantics via _editor_pending staging key; warning text informs user; mirrors custom instruction replace with clearer intent |
| stream_answer called with empty doc_list for ตรวจงาน review and revision (09-01) | Expert review is pure AI judgment on editor content; no RAG retrieval needed |
| _review_apply_pending popped before review_result re-read (09-01) | Ensures revision call executes exactly once per click even across Streamlit reruns |
| citation_ai_result stores cited_text + original_content + doc_count (10-01) | Approval panel needs doc_count for info message; original_content captured at call time for preview expander |
| _build_doc_context uses session-state doc_list only — no storage import (10-01) | doc_list is already populated in session state; avoids module-level import side effects |
| Content truncated to MAX_CONTENT_CHARS=3000 before AI call (10-01) | Prevents token limit issues for long editor content; user-visible caption warns about truncation |

---

## Blockers / Open Issues

None at this time — planning complete, ready to execute.

---

## Accumulated Context

### Roadmap Evolution

- Phase 6 added: Store logged-in users in database for production

---

## Recent Progress

- 2026-03-23: Project initialized — PROJECT.md written with full requirements
- 2026-03-23: Research complete — STACK.md, ARCHITECTURE.md, FEATURES.md, PITFALLS.md created
- 2026-03-23: Planning complete — REQUIREMENTS.md (39 requirements, REQ-001 to REQ-039) and ROADMAP.md (5 phases) created
- 2026-03-24: Plan 01-01 complete — FastAPI skeleton with Pinecone client singleton, pydantic-settings config, full Pydantic schema surface, CORS-enabled app factory (commits: 3fdc28b, cb1092d)
- 2026-03-24: Plan 01-02 complete — Ingest pipeline services: PDF/DOCX/TXT parsing (pdfminer.six OOM-safe), Thai chunking (1000 chars/150 overlap), Pinecone batch upsert (96/batch) with tenacity retry, OpenThaiGPT httpx summary, JSON file storage (commits: ebf32c3, 2e46c88)
- 2026-03-24: Plan 01-03 complete — All API routers: upload with BackgroundTask+SSE (Thai messages), note creation, document listing/deletion (Pinecone vector cleanup), title editing; all wired into main.py (commits: 7825f99, cc2ea84, 74f36db). Phase 1 complete.
- 2026-03-24: Architecture change — Switched from Next.js/Vercel + FastAPI/Render to pure Python Streamlit on VPS (2 vCPU, 8 GB RAM). CLAUDE.md, PROJECT.md, REQUIREMENTS.md, ROADMAP.md all updated. Phase 1 services (ingest, summary, storage, pinecone_client) remain valid and will be imported directly by Streamlit.
- 2026-03-24: Plan 02-01 complete — Streamlit scaffold: app.py with st.set_page_config + sys.path + three-column [1,3,2] shell; requirements.txt (streamlit>=1.55.0, authlib>=1.3.2, all service deps); .streamlit/secrets.toml.example; .gitignore (commits: 0b7f718, 1d386fb)
- 2026-03-24: Plan 02-02 complete — Auth gate + branding: Google OAuth via st.login(), splash screen (pic/logo.jpeg + Thai button), Prompt+Montserrat font injection, header branding (pic/header.jpeg + Thai caption), session init with Pinecone verify + doc_list (commit: d72e84a)
- 2026-03-24: Plan 02-03 complete — Upload panel (components/upload_panel.py) created with background thread ingest, Thai progress polling, title edit, doc list with delete, paste-as-note; wired into app.py left column; human verify approved (commits: 06de2f9, 22edb85). Phase 2 (streamlit-scaffold) fully complete.
- 2026-03-24: Plan 03-01 complete — RAG query service (backend/services/rag.py): Pinecone embed+retrieve, prompt assembly, SSE streaming with think-tag state machine, token usage capture, citation extraction; stream_answer() 3-tuple API (commits: b08eb5e, 4de7d05).
- 2026-03-24: Plan 03-02 complete — Chat panel UI (components/chat_panel.py): streaming chat with st.write_stream, think-tag expander above response, citations + token caption, session state persistence; wired into app.py col_chat; closes all 6 VERIFICATION.md gaps (commits: ee1727f, 4e13898). Phase 3 (rag-chat-pipeline) fully complete.
- 2026-03-24: Plan 04-01 complete — Editor panel (components/editor_panel.py): Sarabun font injection, text area, three AI action buttons (ขยายข้อความ/สรุปข้อความ/แก้ไขข้อความ), staging-key pattern for safe post-stream session state writes; wired into app.py col_editor (commits: 7ebfc6a, 5c4aac9).
- 2026-03-24: Plan 04-02 complete — Dual-mode chat panel: st.tabs() wrapper with Tab 1 (existing RAG chat, zero regression) and Tab 2 (คำสั่งพิเศษ — custom instruction rewrites editor content via stream_answer + _editor_pending staging key); 3 new AppTest tests in TestCustomInstruction (commits: df4124a, 73ee499, 8dc87ec).
- 2026-03-24: Plan 04-03 complete — Right-click bubble JS component: declare_component("right_click_editor") replaces st.text_area; contextmenu bubble with edit/append modes; cmd_id dedup, write_epoch sync, review panel with confirm/cancel; AI result requires explicit user confirmation before modifying editor_content (commit: ae20653). Phase 4 (editor-workspace) fully complete.
- 2026-03-25: Plan 07-01 complete — Document toolbar: 4-button row (นำเข้า/ส่งออก/บันทึก/โหลด) above editor title; Import TXT/DOCX/PDF via existing parsers; Export in-memory DOCX via st.download_button; Save/Save As JSON to saves/; Load from saves/ selectbox — all using _editor_pending staging-key pattern (commit: 5fa0ef5). Phase 7 (document-toolbar) complete.
- 2026-03-25: Plan 09-01 complete — Expert review (ตรวจงาน): centered review button with empty-content guard, REVIEW_SYSTEM structured prompt, _render_review_html() green/red color-coding, แก้ไขตามคำแนะนำ revision button using _editor_pending staging-key (commit: 7989c6b). Phase 9 (expert-review) complete.
- 2026-03-25: Plan 08-01 complete — Research template tab: two-tab editor panel (แก้ไขโครงงานวิจัย + สร้างงานวิจัย); TEMPLATE_OPTIONS/TEMPLATE_PROMPTS for abstract + chapters 1-5; context-aware prompt construction; AI generation streams inline; template_ai_result result panel with confirm (appends via _editor_pending) and cancel (commit: 5d12182). Phase 8 (research-template-tab) complete.
- 2026-03-25: Plan 10-01 complete — Auto-citation (อ้างอิงอัตโนมัติ): APA7 citation prompt with doc-grounding, _build_doc_context() helper, 3000-char truncation guard, streaming preview, approval panel with confirm/_editor_pending staging key and cancel (commit: 31d4d15). Phase 10 (auto-citation) complete. v1.0 milestone DONE.

---

### Quick Tasks Completed

| # | Description | Date | Commit | Directory |
|---|-------------|------|--------|-----------|
| 260324-f6d | Fix header logo size, caption styling, and enforce Thai/English font directives | 2026-03-24 | 389feab | [260324-f6d-fix-header-logo-size-caption-styling-and](./quick/260324-f6d-fix-header-logo-size-caption-styling-and/) |
| 260324-fgv | Decrease header area by half and center the logo | 2026-03-24 | ce08888 | [260324-fgv-decrease-header-area-by-half-and-center-](./quick/260324-fgv-decrease-header-area-by-half-and-center-/) |

---

## Pending Todos

0 pending todos

---

## Session Continuity

Next action: Plan and execute next phase
Stopped at: Completed 10-auto-citation/10-01-PLAN.md

---

*State for Wijaiwai v1.0*
*Last updated: 2026-03-25 — Completed plan 10-01 (auto-citation) — APA7 auto-citation with doc-grounded prompt, approval panel, _editor_pending staging key*
