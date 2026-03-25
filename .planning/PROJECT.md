# Wijaiwai

## What This Is

Wijaiwai is an offline RAG-based AI research assistant built for Thai researchers. Users upload documents (PDF, DOCX, TXT) or paste notes into a knowledge base, then interact with an AI agent via a chat interface that retrieves relevant context from those documents and synthesizes grounded Thai-language responses. The app also features a rich text editor workspace where users can draft and edit research output — with the AI agent able to act on highlighted text or empty-space prompts directly within the editor.

## Core Value

The AI agent answers research questions and edits content ONLY from the user's own uploaded knowledge base — fully offline RAG, zero web scraping, grounded in the user's documents.

## Requirements

### Validated

(None yet — ship to validate)

### Active

**Ingest Pipeline**
- [ ] User can upload PDF, DOCX, or TXT file via left sidebar
- [ ] User can paste raw text as a manual note via left sidebar
- [ ] Backend extracts text from uploaded files (memory-efficient, OOM-safe)
- [ ] Backend sends extracted text to OpenThaiGPT to generate a title and comprehensive summary
- [ ] Backend chunks text, creates embeddings via Pinecone Inference API (multilingual-e5-large), and upserts to Pinecone with metadata (title, summary, source_type)
- [ ] User sees success message with auto-generated title after upload
- [ ] User can manually edit the auto-generated title before it is saved
- [ ] Left sidebar shows a browsable list of all stored documents (title, source_type)
- [ ] User can delete a document from the knowledge base

**Chat Agent (Right Sidebar)**
- [ ] User types a question or command in the chat input
- [ ] Backend performs semantic search on Pinecone using the user's query
- [ ] Retrieved chunks + user prompt are sent to OpenThaiGPT via direct HTTP (httpx), NOT the OpenAI SDK
- [ ] AI response is displayed in the chat bubble
- [ ] AI reasoning (content inside `<think></think>` tags) is displayed above the chat bubble
- [ ] Token usage is displayed per response
- [ ] Each AI response shows a Citations/References section listing the source document titles used
- [ ] Chat supports SSE or polling so the frontend never hits Vercel serverless timeout

**Rich Text Editor (Center)**
- [ ] Center workspace is a rich text editor (e.g., Tiptap)
- [ ] Editor supports Bold and Italic formatting
- [ ] Editor supports font selection including "Sarabun" (Thai font via Google Fonts)
- [ ] Sarabun is the default/primary font in the editor
- [ ] User can highlight text and send it to the AI agent with a command (e.g., "ขยายข้อความนี้")
- [ ] Right-clicking on empty space in the editor shows an AI content-insertion prompt (e.g., "เพิ่มข้อมูลเกี่ยวกับ...")
- [ ] AI edits/insertions from the agent are applied directly into the editor

### Out of Scope

- Web scraping or live internet retrieval — offline RAG only
- User authentication / multi-user accounts — personal single-user tool
- Local embedding models (sentence-transformers) — use Pinecone Inference API only
- Mobile app — web-first
- Real-time collaboration

## Context

- Target users: Thai researchers and academics
- Primary language of the application UI and AI output: Thai
- AI model: OpenThaiGPT accessed via direct HTTP POST to `http://thaillm.or.th/api/openthaigpt/v1/chat/completions`
- API key loaded from `.env` — never hardcoded
- Vector database: Pinecone (multilingual-e5-large via Pinecone Inference API)
- UI framework: Streamlit (pure Python — no JavaScript frontend)
- Deployment: VPS (2 vCPU, 8 GB RAM, 100 GB NVMe SSD, 8 TB bandwidth) — `streamlit run app.py`

## Constraints

- **Runtime**: Must parse PDFs without loading full file into memory (use pdfminer.six page-by-page generator)
- **API**: Must use direct `requests` HTTP calls to OpenThaiGPT — NOT the OpenAI Python SDK; use `"apikey"` header (not Bearer)
- **Embeddings**: Must use Pinecone Inference API (`multilingual-e5-large`) — no local embedding libraries
- **UI**: Pure Python only — Streamlit for all UI; no separate JavaScript frontend
- **Security**: All API keys in `.env` — never committed to version control
- **Deployment**: Single VPS process — `streamlit run app.py`; no separate backend service

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| OpenThaiGPT via direct HTTP | Avoid OpenAI SDK dependency; follow exact API contract | — Pending |
| Pinecone Inference API for embeddings | Avoid RAM overhead of local models | — Pending |
| Streamlit as UI | Pure Python stack — no JS build toolchain; fast iteration | — Decided |
| st.write_stream() for chat | Native Streamlit streaming; no SSE/EventSource needed | — Decided |
| st.text_area for editor workspace | Pure Python; AI writes to session_state.editor_content | — Decided |
| VPS deployment | Full control; no serverless timeout; 8 GB RAM headroom | — Decided |
| No authentication | Personal single-user tool; simpler architecture | — Pending |

---
*Last updated: 2026-03-23 after initialization*
