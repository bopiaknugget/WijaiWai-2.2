# Stack Research

**Domain:** Thai RAG research assistant — Next.js frontend + Python FastAPI backend + Pinecone vector DB
**Researched:** 2026-03-23
**Confidence:** HIGH (core stack) / MEDIUM (OOM mitigation specifics)

---

## Recommended Stack

### Core Technologies

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| Next.js | 15.x (stable) | Frontend framework | App Router + React 19 support. v16 exists but v15 is the proven stable choice as of March 2026. Vercel-native SSE support via Route Handlers. |
| FastAPI | 0.115.x | Python backend API | Async-first, native StreamingResponse + SSE via async generators. Only framework that handles long-running LLM streams without worker timeout hacks. Latest stable ~0.135.x on PyPI. |
| Pinecone Python SDK | 5.x (`pinecone>=5.0.0`) | Vector DB + Inference API | v5 bundles Inference API by default — no separate plugin needed. Supports `upsert_records()` for text-to-vector pipeline and `index.search()` with integrated embeddings. |
| httpx | 0.27.x | HTTP client for OpenThaiGPT | Async-native, streaming-capable (`httpx.AsyncClient` + `response.aiter_lines()`). The project must NOT use the OpenAI SDK — httpx sends raw HTTP POST to `http://thaillm.or.th/api/openthaigpt/v1/chat/completions` with full control over payload. |
| Tiptap | 3.x (`@tiptap/core ^3`) | Rich text editor | v3 is the current stable (3.20.x on npm as of March 2026). Headless, React-native. `BubbleMenu` and `FloatingMenu` built-in for highlight/empty-space AI actions. `FontFamily` extension applies Sarabun via inline CSS span. |
| pdfminer.six | 20231228 | PDF text extraction | **Preferred over pypdf for OOM safety.** Lazy page-by-page parser — does not load the full content stream upfront. pypdf v6.x has documented OOM issues (GitHub issue #3167, #2876) where single pages can consume 3–10 GB RAM on complex PDFs. pdfminer.six processes page-by-page in a generator pattern, keeping RAM bounded. |
| python-docx | 1.1.x | DOCX text extraction | Standard DOCX parser; iterates paragraphs as objects (not a full-load-then-parse model). Pair with chunked iteration to limit per-request memory. |

### Supporting Libraries

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `@tiptap/react` | ^3 | Tiptap React bindings | Required; provides `useEditor`, `EditorContent`, framework-specific `BubbleMenu`/`FloatingMenu` from `@tiptap/react/menus` |
| `@tiptap/extension-text-style` | ^3 | Inline span styling | Required peer of `FontFamily` and `Color`; renders `<span style="...">` |
| `@tiptap/extension-font-family` | ^3 | Font family picker | Needed for Sarabun font selection; configured with a whitelist of allowed fonts |
| `@tiptap/extension-highlight` | ^3 | Text highlight mark | Used to visually mark selected text before triggering AI actions |
| `@tiptap/extension-bubble-menu` | ^3 | Selection popup | Appears on text highlight; houses "Send to AI" button for Thai commands |
| `@tiptap/extension-floating-menu` | ^3 | Empty-line context menu | Appears on empty paragraph; houses "Add content about..." AI insertion prompt |
| `@microsoft/fetch-event-source` | ^2.0.1 | SSE with POST from browser | Native `EventSource` only supports GET. This library wraps `fetch()` to support POST body + SSE — required to send chat payload while streaming response back. |
| `next/font` (built-in) | Next.js built-in | Load Sarabun from Google Fonts | Zero-layout-shift font loading via `next/font/google`. Pass the font CSS variable to Tiptap's editor wrapper and the `FontFamily` extension's default. |
| `sse-starlette` | 2.x | SSE response type for FastAPI | `EventSourceResponse` generator wrapper for FastAPI. Formats `data:` + `\n\n` lines. Handles keep-alive heartbeats to prevent proxy/load balancer disconnects. |
| `python-multipart` | 0.0.9 | File upload parsing in FastAPI | Required for `UploadFile` in FastAPI — multipart form data for PDF/DOCX uploads. |
| `pydantic` | 2.x | Request/response validation | Ships with FastAPI; use v2 models for all API schemas. |
| `python-dotenv` | 1.x | Load `.env` API keys | Load `PINECONE_API_KEY`, `OPENTHAIGPT_API_KEY` at startup — never hardcode. |

### Development Tools

| Tool | Purpose | Notes |
|------|---------|-------|
| `uvicorn` | ASGI server for FastAPI | Use `uvicorn --workers 1` on Render Free (single process, limited RAM). Do NOT use `gunicorn` with multiple workers — each worker holds its own memory footprint and will exhaust Render Free's ~512 MB limit. |
| `uv` or `pip` | Python dependency management | `uv` is faster; either works. Pin exact versions in `requirements.txt` for reproducible Render deploys. |
| ESLint + Prettier | Frontend linting/formatting | Standard Next.js tooling. |
| TypeScript | Type safety for Next.js | Strict mode recommended for editor component props. |

---

## Installation

### Frontend (`/frontend`)

```bash
# Core
npm install next@15 react@19 react-dom@19

# Tiptap v3
npm install @tiptap/core @tiptap/react @tiptap/starter-kit

# Tiptap extensions needed for this project
npm install @tiptap/extension-text-style @tiptap/extension-font-family @tiptap/extension-highlight @tiptap/extension-bubble-menu @tiptap/extension-floating-menu

# SSE POST client
npm install @microsoft/fetch-event-source

# Dev
npm install -D typescript @types/react @types/node eslint prettier
```

### Backend (`/backend`)

```bash
pip install "fastapi[standard]>=0.115" uvicorn[standard] httpx pdfminer.six python-docx "pinecone>=5.0.0" sse-starlette python-multipart python-dotenv pydantic
```

---

## Alternatives Considered

| Recommended | Alternative | When to Use Alternative |
|-------------|-------------|-------------------------|
| `pdfminer.six` | `pypdf>=6` | Only if you need PDF manipulation (split/merge). For text-only extraction with OOM risk, pdfminer.six is safer. |
| `pdfminer.six` | `PyMuPDF (fitz)` | PyMuPDF is faster and also memory-efficient (C library), but adds a binary C dependency that complicates Render Free deploys. Use if PDF parsing becomes a bottleneck and you can accept the compiled dependency. |
| `httpx` | `requests` | `requests` is synchronous only — it will block the FastAPI event loop. Only use `requests` in a sync endpoint or background thread. For the LLM streaming endpoint, `httpx.AsyncClient` with `stream()` is required. |
| `sse-starlette` | Custom `StreamingResponse` | `StreamingResponse(media_type="text/event-stream")` works but requires manual `data:\n\n` formatting and heartbeat management. `sse-starlette` handles all of this automatically. |
| `@microsoft/fetch-event-source` | Native `EventSource` | Native `EventSource` is GET-only and cannot send a JSON body. For the chat endpoint (POST with message body), `fetchEventSource` is the only viable browser-native solution. |
| Next.js 15 | Next.js 16 | v16 is available but Turbopack-by-default is very recent (Oct 2025). v15 has more community validation for production deployments on Vercel. |
| Tiptap v3 | Tiptap v2 | v2 is EOL for active development. v3 replaced tippy.js with Floating UI for BubbleMenu/FloatingMenu — more stable and no tippy WEBPACK errors (known v2 issue). |

---

## What NOT to Use

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| `openai` Python SDK | Project constraint: must use direct HTTP to OpenThaiGPT. The SDK adds dependency weight and routes through OpenAI abstractions that cannot be pointed at `thaillm.or.th` cleanly via `base_url` overrides without risk of breaking on SDK updates. | `httpx.AsyncClient` with explicit POST |
| `sentence-transformers` | Project constraint: no local embedding models. On Render Free, loading a 1.3 GB model like `multilingual-e5-large` into RAM would OOM immediately. | Pinecone Inference API (`pc.inference.embed()` or `idx.upsert_records()`) |
| `pypdf` for large PDFs | Documented OOM: pypdf loads cross-reference tables eagerly and can require 3–10 GB RAM per page on complex PDFs (GitHub issues #3167, #2876, #2790). Render Free has ~512 MB RAM. | `pdfminer.six` with page-by-page generator |
| `gunicorn` with multiple workers | Each worker is an independent Python process; 2 workers × baseline RAM = OOM on Render Free. | `uvicorn --workers 1` |
| `PyPDF2` | Deprecated and unmaintained. Superseded by `pypdf`. | `pdfminer.six` (or `pypdf` for non-OOM-sensitive use cases) |
| `pinecone-client` | Renamed package — was the old name for the Pinecone SDK before v5.1.0. `pip install pinecone-client` now installs an outdated stub. | `pip install pinecone` |
| `langchain` / `llama-index` | Heavy frameworks that pull in `openai`, `tiktoken`, and optionally `sentence-transformers` as transitive dependencies — violating project constraints and adding bloat to Render's memory budget. | Direct Pinecone SDK + httpx |

---

## Stack Patterns by Variant

**Sarabun Thai font in Tiptap:**
- Load via `next/font/google`: `const sarabun = Sarabun({ subsets: ['thai', 'latin'], weight: ['400', '600', '700'] })`
- Expose as CSS variable: `className={sarabun.variable}`, then in CSS: `--font-sarabun: var(--your-variable-name)`
- In Tiptap editor wrapper div: apply `style={{ fontFamily: 'var(--font-sarabun)' }}` as default
- In `FontFamily` extension config: set `types: ['textStyle']` and provide Sarabun as the default font option
- Result: the editor renders Thai glyphs with the correct Sarabun typeface out of the box; users can switch font per selection

**SSE streaming from FastAPI to Next.js:**
- Backend: `sse-starlette`'s `EventSourceResponse` wrapping an async generator that yields `{"data": token}` dicts
- Backend: `httpx.AsyncClient` streams OpenThaiGPT response chunks using `async with client.stream("POST", url, json=payload)` and `async for line in response.aiter_lines()`
- Frontend: `fetchEventSource(url, { method: "POST", body: JSON.stringify(payload), onmessage(ev) { appendToken(ev.data) } })`
- This pattern keeps Vercel Route Handler open as a long-lived connection that bypasses the 10-second serverless timeout by streaming directly from the FastAPI backend

**OOM-safe PDF parsing:**
- Use `pdfminer.six`'s `extract_pages()` generator — yields one `LTPage` at a time, never loading the whole document
- Pattern: `from pdfminer.high_level import extract_pages; for page_layout in extract_pages(file_stream): text = " ".join([el.get_text() for el in page_layout if hasattr(el, 'get_text')])`
- Pass the `UploadFile.file` stream directly — no need to read into a `BytesIO` buffer first
- For DOCX: `doc = Document(file_stream); text = "\n".join(p.text for p in doc.paragraphs)` — python-docx iterates paragraph objects, not a full byte buffer

**Pinecone Inference API upsert pattern:**
- Index must be created with `metric="cosine"`, `spec=ServerlessSpec(...)`, and the integrated embedding model configured at index creation time (not at upsert time)
- For text-to-vector pipeline: `index.upsert_records(namespace=ns, records=[{"_id": id, "text": chunk, "title": title, "source_type": src}])`
- Pinecone handles embedding via `multilingual-e5-large` server-side — no local model needed
- For query: `index.search(namespace=ns, query={"inputs": {"text": user_query}, "top_k": 5})`
- Input type matters: passages use `"passage"` type (set at index level); queries use `"query"` type automatically when using `index.search()`

---

## Version Compatibility

| Package | Compatible With | Notes |
|---------|-----------------|-------|
| `@tiptap/core ^3` | React 18 and React 19 | v3 officially supports both. `useEditor` hook API unchanged from v2 conceptually but import paths changed (`BubbleMenu` now from `@tiptap/react/menus`). |
| `pinecone>=5.0.0` | Python 3.10, 3.11, 3.12, 3.13 | v5 dropped support for Python 3.8 and 3.9. Render Free uses Python 3.11 by default — compatible. |
| `fastapi>=0.115` | pydantic v2 | FastAPI 0.100+ supports pydantic v2 natively. Do not mix pydantic v1 models without explicit `model_config`. |
| `sse-starlette>=2` | FastAPI + Starlette 0.35+ | sse-starlette v2 requires Starlette 0.35+, which ships with FastAPI 0.111+. |
| `httpx>=0.27` | Python asyncio (native) | `httpx.AsyncClient` requires Python 3.8+; `stream()` context manager for chunked reading is stable in 0.27+. |
| `pdfminer.six 20231228` | Python 3.8–3.12 | Pure Python; no compiled dependencies. Works on Render Free without build issues. |

---

## Sources

- [Tiptap FontFamily Extension Docs](https://tiptap.dev/docs/editor/extensions/functionality/fontfamily) — FontFamily + TextStyle peer requirement verified
- [Tiptap BubbleMenu Extension Docs](https://tiptap.dev/docs/editor/extensions/functionality/bubble-menu) — v3 import path change to `@tiptap/react/menus` verified
- [Tiptap Next.js Install Docs](https://tiptap.dev/docs/editor/getting-started/install/nextjs) — App Router integration pattern
- [Tiptap v3 Release](https://tiptap.dev/tiptap-editor-v3) — v3 is current stable (HIGH confidence)
- [Pinecone multilingual-e5-large Model Docs](https://docs.pinecone.io/models/multilingual-e5-large) — 1024 dimensions, cosine metric, 507 token max
- [HuggingFace multilingual-e5-large](https://huggingface.co/intfloat/multilingual-e5-large) — Thai MRR@10: 76.2 on Mr. TyDi benchmark; 100-language support confirmed (HIGH confidence)
- [Pinecone Inference Docs](https://docs.pinecone.io/guides/inference/generate-embeddings) — `upsert_records()` pattern for integrated inference
- [Pinecone Python SDK PyPI](https://pypi.org/project/pinecone/) — v5.x; `pinecone-client` rename confirmed (HIGH confidence)
- [pypdf OOM Issue #3167](https://github.com/py-pdf/pypdf/issues/3167) — Confirmed large content stream OOM in pypdf (HIGH confidence)
- [pypdf OOM Issue #2876](https://github.com/py-pdf/pypdf/issues/2876) — PdfReader OOM on specific PDFs confirmed
- [@microsoft/fetch-event-source npm](https://www.npmjs.com/package/@microsoft/fetch-event-source) — POST + SSE, Azure/Microsoft maintained (HIGH confidence)
- [sse-starlette PyPI](https://pypi.org/project/fastapi-sse/) — EventSourceResponse wrapper for FastAPI
- [FastAPI SSE Tutorial](https://fastapi.tiangolo.com/tutorial/server-sent-events/) — Official SSE pattern
- [FastAPI PyPI](https://pypi.org/project/fastapi/) — Latest 0.135.x confirmed (HIGH confidence)
- Tiptap v3 tippy → Floating UI migration: [GitHub Discussion #5793](https://github.com/ueberdosis/tiptap/discussions/5793) — MEDIUM confidence (community source)

---

*Stack research for: Wijaiwai — Thai RAG research assistant*
*Researched: 2026-03-23*
