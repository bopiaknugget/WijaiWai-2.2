# Architecture Research

**Domain:** RAG-based AI research assistant with rich text editor (Thai-language)
**Researched:** 2026-03-23
**Confidence:** HIGH

## Standard Architecture

### System Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                         NEXT.JS FRONTEND (Vercel)                    │
│                                                                       │
│  ┌───────────────┐  ┌────────────────────────┐  ┌────────────────┐  │
│  │  Upload       │  │  Rich Text Editor       │  │  Chat          │  │
│  │  Sidebar      │  │  (Tiptap)               │  │  Sidebar       │  │
│  │               │  │                         │  │                │  │
│  │  - File drop  │  │  - BubbleMenu (on sel.) │  │  - Chat input  │  │
│  │  - Doc list   │  │  - ContextMenu (r-click)│  │  - Msg stream  │  │
│  │  - Progress   │  │  - insertContentAt()    │  │  - Citations   │  │
│  │    (SSE)      │  │                         │  │  - Think tags  │  │
│  └──────┬────────┘  └───────────┬─────────────┘  └───────┬────────┘  │
│         │                       │                         │           │
│         │           ┌───────────┴─────────────┐          │           │
│         │           │   Shared State (Zustand) │          │           │
│         │           │   - editorRef            │          │           │
│         │           │   - chatMessages          │          │           │
│         │           │   - pendingInsertion      │          │           │
│         │           └─────────────────────────┘          │           │
└─────────┼─────────────────────────────────────────────────┼───────────┘
          │  HTTP POST multipart/form-data                  │  HTTP POST JSON
          │  GET (SSE) /api/upload/progress/:job_id         │  GET (SSE) /api/chat/stream
          ▼                                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        FASTAPI BACKEND (Render Free)                  │
│                                                                       │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐   │
│  │  /api/upload     │  │  /api/note       │  │  /api/chat       │   │
│  │                  │  │                  │  │                  │   │
│  │  POST: receive   │  │  POST: receive   │  │  POST: receive   │   │
│  │  file, spawn     │  │  raw text, chunk │  │  query, run RAG  │   │
│  │  background task │  │  & embed         │  │  pipeline, SSE   │   │
│  │                  │  │                  │  │  stream tokens   │   │
│  │  GET :job_id     │  │  GET /api/note   │  │                  │   │
│  │  SSE progress    │  │  list all notes  │  │  GET: SSE stream │   │
│  └────────┬─────────┘  └────────┬─────────┘  └────────┬─────────┘   │
│           │                     │                      │             │
│  ┌────────┴─────────────────────┴──────────────────────┴──────────┐  │
│  │                         Service Layer                           │  │
│  │                                                                  │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌────────────────────┐    │  │
│  │  │ IngestService│  │  RAGService  │  │ SummaryService     │    │  │
│  │  │              │  │              │  │                    │    │  │
│  │  │ - PDF parse  │  │ - embed query│  │ - generate title   │    │  │
│  │  │ - DOCX parse │  │ - Pinecone   │  │ - generate summary │    │  │
│  │  │ - chunk text │  │   query      │  │ - httpx POST to    │    │  │
│  │  │ - embed chunks│  │ - build     │  │   OpenThaiGPT      │    │  │
│  │  │ - upsert     │  │   prompt     │  │                    │    │  │
│  │  │   Pinecone   │  │ - stream     │  │                    │    │  │
│  │  │              │  │   httpx→SSE  │  │                    │    │  │
│  │  └──────────────┘  └──────────────┘  └────────────────────┘    │  │
│  └─────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
          │                                          │
          ▼                                          ▼
┌──────────────────────┐              ┌──────────────────────────────┐
│  Pinecone (managed)  │              │  OpenThaiGPT (external HTTP) │
│                      │              │                              │
│  - Namespace: default│              │  POST .../chat/completions   │
│  - Index: wijaiwai   │              │  stream: true                │
│  - Inference API:    │              │  Content-Type: application/  │
│    multilingual-e5   │              │  json                        │
│  - Metadata schema   │              │  Authorization: Bearer {key} │
└──────────────────────┘              └──────────────────────────────┘
```

### Component Responsibilities

| Component | Responsibility | Communicates With |
|-----------|---------------|-------------------|
| Upload Sidebar (Next.js) | File/paste input, document list, delete, upload progress display | FastAPI /api/upload, /api/note via SSE |
| Tiptap Editor (Next.js) | Rich text editing, BubbleMenu on selection, ContextMenu on right-click, receives AI text insertions | Chat Sidebar (via shared state), FastAPI /api/chat |
| Chat Sidebar (Next.js) | Chat input, message history, token usage display, citation list, streaming token display | FastAPI /api/chat (SSE), Tiptap editor (via shared state) |
| Shared State (Zustand) | editorRef, chatMessages, pendingInsertion queue, docList | All three panels |
| FastAPI /api/upload | Receive multipart file, spawn background ingest task, return job_id; GET SSE stream for progress | IngestService, Pinecone, SummaryService |
| FastAPI /api/note | Receive raw text paste, chunk+embed+upsert synchronously (small payload) | IngestService, Pinecone, SummaryService |
| FastAPI /api/chat | Receive query + optional highlighted context, run RAG pipeline, SSE stream tokens | RAGService, Pinecone, OpenThaiGPT |
| IngestService | Parse PDF/DOCX/TXT (streaming, memory-safe), chunk text, create embeddings via Pinecone Inference API, upsert vectors with metadata | Pinecone Inference API |
| RAGService | Embed query, semantic search Pinecone, assemble augmented prompt with retrieved chunks, stream response via httpx | Pinecone, OpenThaiGPT |
| SummaryService | POST to OpenThaiGPT (non-streaming) for title and summary generation after ingest | OpenThaiGPT |

## Recommended Project Structure

```
wijaiwai/
├── frontend/                        # Next.js app
│   ├── app/
│   │   ├── layout.tsx               # Root layout, Thai font (Sarabun) injection
│   │   └── page.tsx                 # Three-panel layout shell
│   ├── components/
│   │   ├── upload/
│   │   │   ├── UploadSidebar.tsx    # File drop + paste input + doc list
│   │   │   ├── UploadProgress.tsx   # SSE progress bar component
│   │   │   └── DocList.tsx          # Browsable document list with delete
│   │   ├── editor/
│   │   │   ├── TiptapEditor.tsx     # Editor setup, extensions config
│   │   │   ├── EditorBubbleMenu.tsx # On-selection AI toolbar (highlight-to-prompt)
│   │   │   └── EditorContextMenu.tsx# Right-click AI insertion menu
│   │   └── chat/
│   │       ├── ChatSidebar.tsx      # Chat container
│   │       ├── ChatMessage.tsx      # Single message bubble with think-tag display
│   │       ├── ChatInput.tsx        # Text input + submit
│   │       └── CitationList.tsx     # Source citations per response
│   ├── hooks/
│   │   ├── useUploadSSE.ts          # SSE client for upload progress
│   │   └── useChatSSE.ts            # SSE client for chat token streaming
│   ├── store/
│   │   └── appStore.ts              # Zustand store (editorRef, messages, docList)
│   ├── lib/
│   │   └── api.ts                   # Typed fetch wrappers for FastAPI endpoints
│   └── types/
│       └── index.ts                 # Shared TypeScript types
│
└── backend/                         # FastAPI app
    ├── main.py                      # App factory, CORS, router registration
    ├── routers/
    │   ├── upload.py                # POST /api/upload, GET /api/upload/progress/:id
    │   ├── note.py                  # POST /api/note, GET /api/note
    │   └── chat.py                  # POST /api/chat, GET /api/chat/stream
    ├── services/
    │   ├── ingest.py                # PDF/DOCX/TXT parsing + chunking + embedding
    │   ├── rag.py                   # Query embedding + Pinecone search + prompt assembly
    │   └── summary.py               # Title + summary generation via OpenThaiGPT
    ├── models/
    │   └── schemas.py               # Pydantic request/response models
    ├── core/
    │   ├── config.py                # Settings (env vars, Pinecone index name, etc.)
    │   └── pinecone_client.py       # Pinecone client singleton
    └── .env                         # Never committed — API keys
```

### Structure Rationale

- **frontend/components/ split by panel:** Each panel (upload, editor, chat) is independently replaceable and testable. Cross-panel coordination goes through Zustand store, not prop drilling.
- **frontend/hooks/ for SSE:** SSE connection lifecycle (open/close/reconnect) isolated from UI components. Prevents EventSource leaks on unmount.
- **backend/routers/ per endpoint group:** One router per resource. Makes per-feature builds straightforward — upload can be built and tested before chat exists.
- **backend/services/ isolated:** RAGService has no knowledge of HTTP or SSE. Routers own the streaming loop; services yield data. Enables unit testing services without HTTP overhead.
- **backend/core/ singletons:** Pinecone client initialized once at startup, not per-request. Critical on Render Free where cold-start cost is significant.

## Architectural Patterns

### Pattern 1: Two-Phase Upload (POST → SSE progress stream)

**What:** File upload is split into two HTTP interactions. POST /api/upload accepts the file, spawns a FastAPI BackgroundTask, returns a `job_id` immediately (HTTP 202). Client then opens an SSE connection to GET /api/upload/progress/{job_id} and listens for progress events until a `done` or `error` event arrives.

**When to use:** Any operation that exceeds Vercel's 10-second serverless timeout. PDF parsing + embedding + OpenThaiGPT summarization easily takes 15-60 seconds.

**Trade-offs:** Requires a job state store. For single-user personal tool, an in-memory dict keyed by job_id is sufficient (no Redis needed). State is lost on Render cold start but uploads can simply be retried.

**Example:**
```python
# backend/routers/upload.py
job_store: dict[str, dict] = {}  # In-memory, single-user tool

@router.post("/api/upload")
async def upload_file(file: UploadFile, background_tasks: BackgroundTasks):
    job_id = str(uuid4())
    job_store[job_id] = {"status": "pending", "progress": 0, "message": ""}
    background_tasks.add_task(ingest_pipeline, file, job_id, job_store)
    return {"job_id": job_id}

@router.get("/api/upload/progress/{job_id}")
async def upload_progress(job_id: str):
    async def event_generator():
        while True:
            state = job_store.get(job_id, {})
            yield f"data: {json.dumps(state)}\n\n"
            if state.get("status") in ("done", "error"):
                break
            await asyncio.sleep(0.5)
    return StreamingResponse(event_generator(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
```

```typescript
// frontend/hooks/useUploadSSE.ts
export function useUploadSSE(jobId: string | null) {
  const [progress, setProgress] = useState<UploadProgress | null>(null)
  useEffect(() => {
    if (!jobId) return
    const es = new EventSource(`${BACKEND_URL}/api/upload/progress/${jobId}`)
    es.onmessage = (e) => {
      const data = JSON.parse(e.data)
      setProgress(data)
      if (data.status === "done" || data.status === "error") es.close()
    }
    return () => es.close()
  }, [jobId])
  return progress
}
```

### Pattern 2: Streaming RAG Response via SSE (token-by-token)

**What:** Chat POST initiates the RAG pipeline. The endpoint is itself a streaming response that: (1) embeds the query, (2) queries Pinecone, (3) assembles the augmented prompt, (4) opens a streaming httpx request to OpenThaiGPT, then (5) re-streams each token as an SSE event. A terminal event carries citations metadata.

**When to use:** All chat interactions. Prevents Vercel timeout on long LLM responses and gives users visible token-by-token output.

**Trade-offs:** httpx async streaming inside a FastAPI StreamingResponse requires careful async context management. The SSE connection must outlive the LLM call. Use `httpx.AsyncClient` with `stream()` context manager.

**Example:**
```python
# backend/services/rag.py
async def stream_rag_response(query: str, context_chunks: list[dict]):
    """Yields SSE-formatted strings: tokens, then final citations event."""
    augmented_prompt = build_prompt(query, context_chunks)
    async with httpx.AsyncClient(timeout=120) as client:
        async with client.stream(
            "POST",
            OPENTHAIGPT_URL,
            headers={"Authorization": f"Bearer {settings.OPENTHAIGPT_KEY}"},
            json={"model": "openthaigpt", "messages": [...], "stream": True},
        ) as response:
            async for line in response.aiter_lines():
                if line.startswith("data:"):
                    chunk = json.loads(line[5:].strip())
                    token = chunk["choices"][0]["delta"].get("content", "")
                    if token:
                        yield f"data: {json.dumps({'type': 'token', 'content': token})}\n\n"
    # After LLM stream ends, emit citations
    citations = [{"title": c["metadata"]["title"], "doc_id": c["metadata"]["doc_id"]}
                 for c in context_chunks]
    yield f"data: {json.dumps({'type': 'citations', 'sources': citations})}\n\n"
    yield "data: [DONE]\n\n"
```

### Pattern 3: Tiptap Editor ↔ Chat Agent Integration

**What:** Two editor interaction surfaces — BubbleMenu (on text selection) and ContextMenu (on right-click in empty space) — both funnel into the same chat endpoint with different prompt prefixes. The AI response is streamed token-by-token into the chat panel, then the final text is inserted into the editor at the saved cursor position using `editor.commands.insertContentAt()`.

**When to use:** Whenever the AI is acting on editor content rather than answering a freeform question. The distinction is in the prompt construction (the selected text or "insert here" context), not in a separate endpoint.

**Trade-offs:** Cursor position must be captured before the async chat call, because the user may click elsewhere during streaming. Store `savedPosition` in Zustand at the moment the user triggers the command, restore it for insertion.

**Example:**
```typescript
// frontend/components/editor/EditorBubbleMenu.tsx
function handleSendToAI(command: string) {
  const { from, to } = editor.state.selection
  const selectedText = editor.state.doc.textBetween(from, to)
  // Save position before async operation
  useAppStore.getState().setPendingInsertion({ from, to, replace: true })
  // Route to chat sidebar with pre-filled prompt
  useAppStore.getState().setChatDraft(`${command}: "${selectedText}"`)
}

// frontend/components/chat/ChatSidebar.tsx — after stream completes:
function insertAIResponseIntoEditor(fullResponse: string) {
  const pending = useAppStore.getState().pendingInsertion
  if (!pending) return
  const editorRef = useAppStore.getState().editorRef
  editorRef?.commands.insertContentAt(
    { from: pending.from, to: pending.to },
    fullResponse
  )
  useAppStore.getState().clearPendingInsertion()
}
```

### Pattern 4: Pinecone Metadata Schema for Citation and Filtering

**What:** Every vector upserted to Pinecone carries a standardized metadata payload. This enables: (a) deleting all chunks for a document by filtering on `doc_id`, (b) returning source titles/types in citations, (c) ordering chunks within a document via `chunk_index` for coherent prompt assembly.

**When to use:** At ingest time. All fields must be set during upsert — they cannot be patched later without re-embedding.

**Schema:**
```python
# backend/models/schemas.py
class VectorMetadata(BaseModel):
    doc_id: str          # UUID — groups all chunks of one document
    title: str           # Auto-generated by OpenThaiGPT (editable by user)
    summary: str         # Document-level summary for context injection
    source_type: str     # "pdf" | "docx" | "txt" | "note"
    chunk_index: int     # 0-based position within document
    chunk_total: int     # Total chunks in document (for progress display)
    text: str            # Raw chunk text (stored in metadata for retrieval)
```

**Deletion pattern:**
```python
# Delete all chunks for a document
index.delete(filter={"doc_id": {"$eq": doc_id}})
```

## Data Flow

### Flow 1: Document Upload (File)

```
User drops file in Upload Sidebar
    │
    ▼ POST /api/upload (multipart/form-data)
FastAPI receives UploadFile
    │
    ├─► Returns {"job_id": "abc123"} immediately (HTTP 202)
    │
    └─► BackgroundTask: ingest_pipeline(file, job_id)
            │
            ├── Parse file (streaming: pypdf reader page-by-page for PDF)
            │       job_store[job_id] = {progress: 10, message: "กำลังอ่านไฟล์"}
            │
            ├── Chunk text (fixed-size chunks, ~500 tokens, 50-token overlap)
            │       job_store[job_id] = {progress: 30, message: "กำลังแบ่งข้อความ"}
            │
            ├── POST to OpenThaiGPT → generate title + summary (non-streaming)
            │       job_store[job_id] = {progress: 50, message: "กำลังสร้างสรุป"}
            │
            ├── Pinecone Inference API → embed all chunks (batch)
            │       job_store[job_id] = {progress: 70, message: "กำลังสร้าง embeddings"}
            │
            ├── Pinecone upsert vectors with metadata
            │       job_store[job_id] = {progress: 90, message: "กำลังบันทึก"}
            │
            └── job_store[job_id] = {status: "done", title: "...", doc_id: "..."}

Meanwhile (parallel):
Frontend EventSource listening on GET /api/upload/progress/abc123
    │
    ├── Receives progress events every 500ms
    ├── Updates progress bar in Upload Sidebar
    └── On status="done": shows success toast with title, closes EventSource,
        refreshes doc list, prompts user to edit title if desired
```

### Flow 2: Chat RAG Query

```
User types question in Chat Input → Submit
    │
    ▼ POST /api/chat  {query: "...", context?: "highlighted text"}
FastAPI /api/chat
    │
    └─► Returns StreamingResponse (text/event-stream)
            │
            ├── Embed query via Pinecone Inference API
            │
            ├── Pinecone query (top_k=5, returns chunks + metadata)
            │
            ├── Assemble augmented prompt:
            │   [System: Thai researcher assistant, cite sources]
            │   [Context chunks with doc titles]
            │   [User query]
            │
            ├── httpx.stream POST to OpenThaiGPT (stream=True)
            │       For each token:
            │       ├── If inside <think>...</think>: yield {type: "think", content: token}
            │       └── Otherwise: yield {type: "token", content: token}
            │
            └── After LLM stream ends:
                yield {type: "citations", sources: [{title, doc_id, source_type}]}
                yield "data: [DONE]\n\n"

Frontend useChatSSE:
    ├── Receives "think" events → appends to think buffer → shows above bubble
    ├── Receives "token" events → appends to message buffer → streams into chat bubble
    ├── Receives "citations" event → renders CitationList component
    └── Receives "[DONE]" → closes stream, re-enables input
```

### Flow 3: Highlight-to-Prompt (Editor → AI → Editor)

```
User selects text in Tiptap Editor
    │
    ▼ BubbleMenu appears
User clicks AI command (e.g., "ขยายข้อความนี้")
    │
    ├── Capture selection range {from, to}
    ├── Save to Zustand: pendingInsertion = {from, to, replace: true}
    ├── Set chatDraft = `ขยายข้อความนี้: "${selectedText}"`
    └── Focus Chat Sidebar input (auto-submit)
            │
            ▼ Same as Flow 2 (POST /api/chat)
            │
            └── Stream completes → full response text assembled
                    │
                    └── insertAIResponseIntoEditor(fullText)
                            │
                            └── editor.commands.insertContentAt(
                                    {from, to},   ← saved position
                                    fullText       ← replaces selection
                                )
```

### Flow 4: Right-Click Empty Space (Insert New Content)

```
User right-clicks in empty area of Tiptap Editor
    │
    ▼ ContextMenu appears with prompt input
User types: "เพิ่มข้อมูลเกี่ยวกับ quantum entanglement"
    │
    ├── Capture cursor position {from: currentPos}
    ├── Save to Zustand: pendingInsertion = {from: currentPos, replace: false}
    └── Submit to /api/chat (same endpoint, different prompt context)
            │
            └── Stream completes → insertContentAt(currentPos, fullText)
                    (inserts at point, does not replace anything)
```

### State Management

```
Zustand AppStore
    ├── editorRef: Editor | null           (set once on Tiptap mount)
    ├── docList: DocMetadata[]             (refreshed after upload/delete)
    ├── chatMessages: ChatMessage[]        (append-only during session)
    ├── pendingInsertion: InsertionTarget | null  (set by editor, cleared by chat)
    └── chatDraft: string                  (set by editor commands, consumed by ChatInput)
```

## API Contracts

### POST /api/upload

**Request:** `multipart/form-data` with `file: UploadFile`

**Response (HTTP 202):**
```json
{ "job_id": "uuid-string" }
```

**Error (HTTP 422/500):**
```json
{ "detail": "error message" }
```

### GET /api/upload/progress/{job_id}

**Response:** `text/event-stream`

SSE events (JSON in `data:` field):
```
data: {"status": "processing", "progress": 30, "message": "กำลังแบ่งข้อความ"}\n\n
data: {"status": "done", "progress": 100, "title": "...", "doc_id": "uuid"}\n\n
data: {"status": "error", "message": "error detail"}\n\n
```

**Headers required:**
```
Cache-Control: no-cache
X-Accel-Buffering: no
Content-Type: text/event-stream
```

### POST /api/note

**Request (JSON):**
```json
{ "text": "raw pasted text content" }
```

**Response (HTTP 200):**
```json
{ "doc_id": "uuid", "title": "auto-generated title", "chunk_count": 4 }
```

### GET /api/note

**Response (HTTP 200):**
```json
{
  "documents": [
    { "doc_id": "uuid", "title": "...", "source_type": "pdf", "chunk_count": 12 }
  ]
}
```

### DELETE /api/note/{doc_id}

**Response (HTTP 200):**
```json
{ "deleted": true, "doc_id": "uuid" }
```

### POST /api/chat

**Request (JSON):**
```json
{
  "query": "คำถามของผู้ใช้",
  "context": "highlighted text from editor (optional)",
  "mode": "chat" | "insert" | "expand"
}
```

**Response:** `text/event-stream`

SSE event types (JSON in `data:` field):
```
data: {"type": "think", "content": "token"}\n\n       ← <think> tag content
data: {"type": "token", "content": "token"}\n\n       ← response content
data: {"type": "usage", "prompt_tokens": 450, "completion_tokens": 210}\n\n
data: {"type": "citations", "sources": [{"title": "...", "doc_id": "...", "source_type": "pdf"}]}\n\n
data: [DONE]\n\n
```

## Integration Points

### External Services

| Service | Integration Pattern | Notes |
|---------|---------------------|-------|
| Pinecone Inference API | `pinecone.inference.embed()` for chunks and queries; `index.upsert()` for storing | Use batch embed for chunks at ingest. Single embed per query at chat time. Model: `multilingual-e5-large`. |
| OpenThaiGPT | Direct `httpx.AsyncClient.stream()` POST to `http://thaillm.or.th/api/openthaigpt/v1/chat/completions` | NOT the OpenAI SDK. Auth via `Authorization: Bearer {key}`. Set `timeout=120` for long generations. |
| Vercel (frontend host) | Static Next.js export + API routes disabled for SSE; SSE comes from FastAPI backend directly | Vercel serverless functions have 10s timeout — never proxy SSE through Next.js API routes. EventSource must point directly to Render backend URL. |
| Render Free Tier (backend) | Uvicorn ASGI server, single worker | Free tier sleeps after inactivity — first upload after sleep will be slow. Memory limit ~512MB; streaming PDF parsing is mandatory. |

### Internal Boundaries

| Boundary | Communication | Notes |
|----------|---------------|-------|
| Upload Sidebar ↔ Chat Sidebar | Zustand store only (no direct component coupling) | Panels never import each other. All cross-panel state flows through store. |
| Tiptap Editor ↔ Chat Sidebar | Zustand `pendingInsertion` + `editorRef` | Editor sets pendingInsertion; Chat reads it and calls `insertContentAt` after stream. |
| Next.js ↔ FastAPI | Direct HTTP (not Next.js API route proxies for SSE) | CORS configured on FastAPI to allow Vercel domain. EventSource uses full Render URL. |
| FastAPI Routers ↔ Services | Function calls only (no message queue) | Services are sync/async Python functions. Routers own HTTP context; services are pure logic. |
| IngestService ↔ Pinecone | `pinecone_client.py` singleton | Single client instance shared across requests. Initialized at startup in `main.py` lifespan. |

## Suggested Build Order

The build order follows a strict dependency graph. Each phase delivers a working vertical slice.

```
Phase 1: FastAPI skeleton + Pinecone ingest
    ├── /api/upload endpoint (no SSE yet — synchronous OK for testing)
    ├── IngestService: PDF/DOCX/TXT parsing + chunking
    ├── Pinecone upsert with metadata schema
    └── SummaryService: title + summary via OpenThaiGPT
    [Validates: Pinecone integration, OpenThaiGPT HTTP contract, OOM-safe parsing]

Phase 2: SSE infrastructure
    ├── Convert /api/upload to BackgroundTask + SSE progress stream
    ├── Frontend useUploadSSE hook
    └── Upload Sidebar with progress bar
    [Validates: SSE contract, Vercel timeout bypass]

Phase 3: RAG pipeline + chat streaming
    ├── /api/chat with Pinecone query + OpenThaiGPT streaming
    ├── Citation metadata extraction from retrieved chunks
    └── Frontend useChatSSE + ChatSidebar (text-only, no editor integration yet)
    [Validates: RAG retrieval quality, think-tag parsing, citation rendering]

Phase 4: Three-panel UI + Tiptap editor
    ├── Layout shell (three panels)
    ├── Tiptap editor with Sarabun font + Bold/Italic
    ├── Document list in Upload Sidebar
    └── Chat Sidebar wired to live backend
    [Validates: full user flow end-to-end]

Phase 5: Editor ↔ AI integration
    ├── BubbleMenu on text selection (highlight-to-prompt)
    ├── ContextMenu on right-click (insert prompt)
    ├── Zustand pendingInsertion flow
    └── insertContentAt after stream completion
    [Validates: editor integration, position capture before async op]
```

**Why this order:**
- Phase 1 before Phase 2: SSE progress events need something real to report. Building ingest first gives the background task meaningful work.
- Phase 2 before Phase 3: Proves the SSE pattern works before applying it to the more complex streaming RAG pipeline.
- Phase 3 before Phase 4: RAG quality must be validated against real documents before building the full UI around it. Terminal-testable with `curl`.
- Phase 4 before Phase 5: Editor must exist before editor integrations. Avoids building AI hooks against a non-existent editor instance.

## Anti-Patterns

### Anti-Pattern 1: Proxying SSE Through Next.js API Routes

**What people do:** Build a `/api/chat` Next.js route that forwards the request to FastAPI and re-streams the SSE.

**Why it's wrong:** Vercel serverless functions have a hard 10-second timeout. A streaming response longer than 10 seconds will be cut off mid-stream, causing incomplete AI responses with no error signal to the user.

**Do this instead:** Point `EventSource` and streaming `fetch` calls directly at the FastAPI Render URL. Configure FastAPI CORS to allow the Vercel deployment domain. Keep Next.js purely as a static UI host.

### Anti-Pattern 2: Loading Full PDF Into Memory

**What people do:** `content = await file.read()` then `PdfReader(io.BytesIO(content))`.

**Why it's wrong:** Render Free Tier has ~512MB RAM. A 50MB PDF read entirely into memory plus ProseMirror overhead can trigger OOM kills, crashing the worker.

**Do this instead:** Save uploaded file to a temp path, open with `pypdf.PdfReader(file_path)` which reads page-by-page. Delete temp file after processing. For DOCX, `python-docx` reads from file path without loading full binary.

### Anti-Pattern 3: Calling OpenThaiGPT with OpenAI Python SDK

**What people do:** `from openai import OpenAI; client = OpenAI(api_key=..., base_url=...)`.

**Why it's wrong:** The OpenAI SDK adds abstractions and may alter headers, request format, or streaming parsing in ways that break compatibility with non-OpenAI endpoints. The OpenThaiGPT API contract must be respected exactly.

**Do this instead:** Use `httpx.AsyncClient` directly. POST to the full URL, set `Authorization: Bearer {key}` manually, parse streaming response lines with `aiter_lines()`.

### Anti-Pattern 4: Storing Chunk Text Only in Pinecone, Not in Metadata

**What people do:** Store only `doc_id`, `title`, `chunk_index` in Pinecone metadata — no `text` field — assuming the text can be re-fetched from the original file.

**Why it's wrong:** The original file is not stored anywhere (Render Free has no persistent disk). The chunk text must be in the metadata to be retrievable at query time for prompt assembly.

**Do this instead:** Store `text: str` in the vector metadata. Pinecone supports 40KB of metadata per vector — a 500-token chunk is well within this limit.

### Anti-Pattern 5: Capturing Cursor Position Inside the Stream Callback

**What people do:** Try to get the editor cursor position when the AI response finishes streaming, to know where to insert text.

**Why it's wrong:** The user may have clicked elsewhere in the editor during the (potentially 10-30 second) streaming operation. The cursor will be at a different position than when the user triggered the AI command.

**Do this instead:** Capture `editor.state.selection` at the exact moment the user clicks the AI command button (synchronously, before any async operation). Store in Zustand as `pendingInsertion`. Use this saved position for `insertContentAt` regardless of where the cursor is when the stream completes.

## Scaling Considerations

This is a single-user personal tool. Scaling is not a concern for v1. The notes below are for awareness only.

| Scale | Architecture Adjustments |
|-------|--------------------------|
| Single user (target) | In-memory job_store for upload progress. Single Render worker. Pinecone serverless free tier. |
| 10 concurrent users | Replace in-memory job_store with Redis. Add Render paid tier for persistent workers. |
| 100+ users | Add user namespacing in Pinecone (one namespace per user). Authentication required. Background task queue (Celery or ARQ). |

**First bottleneck (if ever scaled):** In-memory job_store is lost on worker restart. Replace with Redis sorted set keyed by job_id as first scaling step.

## Sources

- [Server-Sent Events — FastAPI official docs](https://fastapi.tiangolo.com/tutorial/server-sent-events/)
- [FastAPI SSE for LLM token streaming (Medium)](https://medium.com/@hadiyolworld007/fastapi-sse-for-llm-tokens-smooth-streaming-without-websockets-001ead4b5e53)
- [Stream LLM output in FastAPI — 2025 tutorial](https://junkangworld.com/blog/stream-llm-output-in-fastapi-a-5-step-2025-tutorial)
- [SSE streaming LLM responses in Next.js — Upstash Blog](https://upstash.com/blog/sse-streaming-llm-responses)
- [Server-Sent Events don't work in Next.js API routes — Vercel GitHub Discussion](https://github.com/vercel/next.js/discussions/48427)
- [Tiptap BubbleMenu extension docs](https://tiptap.dev/docs/editor/extensions/functionality/bubble-menu)
- [Tiptap insertContentAt command docs](https://tiptap.dev/docs/editor/api/commands/content/insert-content-at)
- [Tiptap Custom LLM integration docs](https://tiptap.dev/docs/content-ai/capabilities/generation/custom-llms)
- [Pinecone metadata filtering docs](https://docs.pinecone.io/guides/search/filter-by-metadata)
- [Pinecone understanding metadata docs](https://docs.pinecone.io/guides/data/understanding-metadata)
- [Citation-Aware RAG — Tensorlake](https://www.tensorlake.ai/blog/rag-citations)
- [RAG pipeline explained — Dextralabs 2025](https://dextralabs.com/blog/rag-pipeline-explained-diagram-implementation/)
- [FastAPI file upload with background tasks — Medium](https://medium.com/@marcelo.benencase/file-uploading-and-background-tasks-on-fastapi-883d73f5ea61)

---
*Architecture research for: Wijaiwai — Thai RAG research assistant*
*Researched: 2026-03-23*
