# Roadmap — Wijaiwai v1.0

**Milestone:** v1.0 — Core RAG Research Assistant
**Total Phases:** 5
**Status:** Executing
**Updated:** 2026-03-24 — Architecture changed to pure Python + Streamlit on VPS

---

## Phase Overview

| # | Name | Goal | Status |
|---|------|------|--------|
| 1 | backend-foundation | FastAPI services layer (ingest, summary, storage, Pinecone) | complete |
| 2 | 3/3 | Complete   | 2026-03-24 |
| 3 | 2/2 | Complete   | 2026-03-24 |
| 4 | 3/3 | Complete   | 2026-03-25 |
| 5 | polish-and-deploy | Font injection, Thai UI copy audit, VPS deploy config, end-to-end test | planned |

---

## Phase 1 — backend-foundation

**Goal:** A working Python service layer that can ingest PDF/DOCX/TXT files, chunk them with Thai-aware character splitting, embed via Pinecone Inference API, upsert vectors with full metadata, and generate title + summary via OpenThaiGPT. All OOM pitfalls addressed from the start.

**Requirements covered:** REQ-001 through REQ-007, REQ-014, REQ-015, REQ-016, REQ-032, REQ-036

**Plans:** 3/3 plans complete

Plans:
- [x] 01-01-PLAN.md — Backend project skeleton + core infrastructure (config, Pinecone client, schemas, app factory)
- [x] 01-02-PLAN.md — Ingest pipeline services (file parsing, Thai chunking, embedding/upsert, summary, storage)
- [x] 01-03-PLAN.md — API endpoints (upload with BackgroundTask+SSE, note, documents CRUD) + router wiring

**Note:** FastAPI routers from Phase 1 are superseded by the Streamlit architecture — services (ingest.py, summary.py, storage.py, pinecone_client.py) are reused directly by the Streamlit app. FastAPI files are kept as reference but not the deployment target.

**Success criteria:**
- run_ingest_pipeline() accepts a file path + filename → chunks, embeds, upserts to Pinecone, returns doc_id + title
- generate_title_and_summary() calls OpenThaiGPT with correct "apikey" header and "/model" model name
- Pinecone index exists with dimension=1024, cosine metric; startup assertion passes
- pdfminer.six extract_pages() used; no full file load into memory
- Batch embed with retry (tenacity) on Pinecone 429
- store_document() saves doc metadata to summaries.json

**Key decisions locked:**
- pdfminer.six (not pypdf) for OOM safety
- requests (sync) for OpenThaiGPT — "apikey" header, "/model" model name
- Character-based chunking ~1000 chars / 150-char overlap with Thai-aware separators
- Pinecone dimension 1024, cosine, multilingual-e5-large via Inference API

**Dependencies:** None (first phase)

---

## Phase 2 — streamlit-scaffold

**Goal:** Bootstrap the Streamlit application with full branding (header, favicon, fonts), Google OAuth gate, three-column layout shell (1:3:2), and Upload panel (left column) with file upload, real-time progress, document list, delete, and paste-as-note. Wires directly to Phase 1 services.

**Requirements covered:** REQ-008 through REQ-013, REQ-032 through REQ-044

**Locked decisions:**
- Column ratio: 1:3:2
- Header: /pic/header.jpeg + Thai caption
- Favicon: /pic/logo.jpeg
- Fonts: Prompt (Thai) + Montserrat (English) via injected CSS
- Auth: Google OAuth 2.0 (credentials in .env)
- Dev callback: http://localhost:8501/oauth2callback (Streamlit st.login() hardcodes this path)

**Success criteria:**
- `streamlit run app.py` launches; Google OAuth login page shown to unauthenticated users
- After login: header image + caption displayed; favicon set; Prompt + Montserrat fonts active
- Three-column layout renders at 1:3:2 ratio
- st.file_uploader accepts PDF, DOCX, TXT; pipeline runs in background thread
- st.progress() updates with Thai stage messages: "กำลังอ่านไฟล์" → "กำลังแบ่งข้อความ" → "กำลังสร้าง embeddings" → "บันทึกเรียบร้อย"
- After upload: auto-generated title editable in st.text_input(); confirmed title saved
- Document list shows all docs with title + source_type badge + delete button
- Delete with confirmation; list updates on success
- Paste-as-note form (st.text_area + submit) available in upload panel
- st.session_state.doc_list populated from storage.json on app load
- All UI copy in Thai

**Plans:** 3/3 plans complete

Plans:
- [x] 02-01-PLAN.md — Project scaffold (app.py, requirements.txt, secrets template, three-column layout)
- [x] 02-02-PLAN.md — Branding + auth (fonts, splash screen, Google OAuth gate, header image, session init)
- [x] 02-03-PLAN.md — Upload panel (file upload, background ingest, progress, title edit, doc list, delete, paste-note)

**Dependencies:** Phase 1 (run_ingest_pipeline, storage service must work)

---

## Phase 3 — rag-chat-pipeline

**Goal:** Full RAG query service + streaming Chat panel. st.write_stream() delivers token-by-token responses. Think-tag parsing, citations, and token usage displayed in the right column.

**Requirements covered:** REQ-017 through REQ-025

**Plans:** 2/2 plans complete

Plans:
- [x] 03-01-PLAN.md — RAG query service (embed, retrieve, augment, stream with think-tag state machine)
- [x] 03-02-PLAN.md — Chat panel UI (st.chat_input, st.write_stream, think expander, citations, token usage) + app.py wiring [gap closure]

**Success criteria:**
- services/rag.py: embed query → Pinecone top_k=5 → assemble augmented prompt → stream OpenThaiGPT tokens via requests (stream=True) → yield tokens as generator
- st.chat_input() captures user query; spinner shown during generation
- st.write_stream() renders AI response token-by-token inside st.chat_message("assistant")
- `<think>...</think>` content extracted before display; shown in st.expander("ความคิด") above response
- Citations (source doc titles + source_type) shown below each AI response
- Token usage shown as st.caption() below response
- st.session_state.chat_messages persists conversation history within session
- End-to-end test: upload a Thai PDF → ask a question → receive a grounded, cited response

**Dependencies:** Phase 1 (Pinecone + ingest must have real documents), Phase 2 (app shell must exist)

---

## Phase 4: editor-workspace

**Goal:** Center panel text editor workspace. st.text_area() as the writing surface. AI action buttons (ขยาย, สรุป, แก้ไข) + custom instruction input. AI writes results back into the editor via session state.

**Requirements covered:** REQ-026 through REQ-031

**Success criteria:**
- Center column shows st.text_area() with placeholder "เริ่มเขียนที่นี่..."
- Content stored in st.session_state.editor_content; persists across reruns within session
- Buttons: "ขยายข้อความ", "สรุปข้อความ", "แก้ไขข้อความ", + custom instruction st.text_input()
- Clicking an action button calls RAG pipeline with editor content + instruction → streams result
- Generated content replaces or appends to st.session_state.editor_content based on action type
- Sarabun Thai font injected via st.markdown CSS for the editor area
- Empty placeholder: "เริ่มเขียนที่นี่..."

**Dependencies:** Phase 3 (RAG pipeline must work for AI actions)

---

## Phase 5: polish-and-deploy

**Goal:** Thai UI copy audit, Sarabun font injection throughout, VPS deploy configuration (systemd service or screen), end-to-end smoke test, README.

**Requirements covered:** REQ-033, REQ-034

**Success criteria:**
- All UI text in Thai (labels, placeholders, buttons, errors, empty states)
- Sarabun font applied to editor and chat panels via injected CSS
- App runs stably on VPS with `streamlit run app.py --server.port 8501 --server.address 0.0.0.0`
- systemd service file (or equivalent) for auto-restart on reboot
- End-to-end flow verified: upload PDF → ask question → get cited response → AI edits editor content
- README with setup and run instructions

**Dependencies:** Phases 2, 3, 4 complete

---

## Milestone Completion Criteria

All 5 phases complete AND:
- [ ] End-to-end flow verified: Upload PDF → ask question → get cited response
- [ ] Editor AI actions verified: enter text → "ขยายข้อความ" → result appears in editor
- [ ] Deployed and running on VPS (accessible via IP:8501)
- [ ] Memory stays below 4 GB during a 20-page PDF upload (well within 8 GB VPS limit)

### Phase 6: Store logged-in users in database for production

**Goal:** [To be planned]
**Requirements**: TBD
**Depends on:** Phase 5
**Plans:** 0 plans

Plans:
- [ ] TBD (run /gsd:plan-phase 6 to break down)

---

## Phase 7 — document-toolbar

**Goal:** Add a toolbar row above the editor title with four document management buttons: Import (DOCX/PDF/TXT → editor), Export (editor → DOCX download), Save/Save As (named JSON files in `saves/`), and Load (restore saved content + title). No AI involved — pure file I/O.

**Depends on:** Phase 4
**Plans:** 1/1 plans complete

Plans:
- [x] 07-01-PLAN.md — Document toolbar (import/export/save/load)

**Success criteria:**
- Toolbar row with 4 buttons renders above editor title in a single row
- Import loads DOCX/PDF/TXT file text into editor (via `_editor_pending`)
- Export downloads a valid `.docx` file of editor content
- Save As writes `saves/<name>.json`; Save overwrites; Load restores content + title
- No `StreamlitAPIException` — all writes use staging-key pattern

---

## Phase 8 — research-template-tab

**Goal:** Add a "สร้างงานวิจัย" tab next to the editor tab. Tab contains a template selector (Abstract, Chapter 1–5). On submit, AI generates the section content and result appears below the editor for user confirmation before insertion.

**Depends on:** Phases 3, 4
**Plans:** 1/1 plans complete

Plans:
- [x] 08-01-PLAN.md — Research template tab (selectbox + AI generation + result panel)

**Success criteria:**
- Two tabs render: "แก้ไขโครงงานวิจัย" (existing, zero regression) and "สร้างงานวิจัย" (new)
- Selectbox shows 6 options: Abstract + Chapters 1–5
- AI generates section content using RAG + editor title + existing content as context
- Result panel shows below editor with confirm (appends to editor) / cancel buttons
- Active tab persists across reruns

---

## Phase 9 — expert-review

**Goal:** Add a centered "ตรวจงาน" button below the editor. AI acts as expert academic reviewer: scores content, highlights strengths (green) and weaknesses (red), provides concise recommendations. A follow-up "แก้ไขตามคำแนะนำ" button applies the suggested changes to the editor.

**Depends on:** Phases 3, 4
**Plans:** 1/1 plans complete

Plans:
- [x] 09-01-PLAN.md — Expert review button + colored output + apply-recommendations flow

**Success criteria:**
- "ตรวจงาน" button renders centered below editor
- Empty editor shows warning, no API call
- Review result shows score, green-colored strengths, red-colored weaknesses
- "แก้ไขตามคำแนะนำ" calls AI with revision prompt and loads result into editor
- All editor writes use `_editor_pending` staging-key pattern

---

## Phase 10 — auto-citation

**Goal:** Add an "อ้างอิงอัตโนมัติ" button. AI reads editor content + knowledge base document metadata and generates APA7 in-text citations and a reference list. Result shown for user approval before inserting into editor.

**Depends on:** Phases 1, 2, 3, 4
**Plans:** 1/1 plans complete

Plans:
- [x] 10-01-PLAN.md — Auto citation APA7 (prompt engineering + approval flow)

**Success criteria:**
- Button visible in editor panel
- Empty editor or empty doc_list shows appropriate warning
- AI generates annotated content with `[doc_name]` citations + APA7 reference list
- Preview panel with info message before confirm
- "ยืนยัน" replaces editor content via `_editor_pending`; "ยกเลิก" clears without change
- Citations reference only documents in `doc_list` (no hallucinated sources)

---

*Roadmap for Wijaiwai v1.0 — Thai RAG Research Assistant*
*Created: 2026-03-23 | Updated: 2026-03-25 (added phases 7–10: toolbar, template, review, citation)*
