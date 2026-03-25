# Pitfalls Research

**Domain:** Thai RAG Research Assistant (Pinecone + FastAPI + Next.js + Tiptap)
**Researched:** 2026-03-23
**Confidence:** HIGH (most pitfalls verified via official docs, GitHub issues, or multiple sources)

---

## Critical Pitfalls

### Pitfall 1: Pinecone Index Dimension Is Immutable — Wrong Dimension Destroys the Index

**What goes wrong:**
You create a Pinecone index with the wrong dimension (e.g., 768 or 1536 instead of 1024) and then attempt to upsert vectors from `multilingual-e5-large`, which outputs 1024-dimensional vectors. Every upsert fails with: `"Vector dimension does not match the dimension of the index"`. The only fix is to delete the index and recreate it — all stored vectors are lost.

**Why it happens:**
Developers either copy an index creation snippet from a tutorial that used a different model (text-embedding-ada-002 outputs 1536, all-MiniLM-L6-v2 outputs 384), or they skip checking the model spec before index creation. The error surfaces only at upsert time, not at index creation time.

**How to avoid:**
- Pin the dimension to 1024 at index creation. The official `multilingual-e5-large` spec in Pinecone Inference API is: max input tokens 507, output dimensions 1024, similarity metric cosine.
- Use the `create_index_for_model` API method instead of `create_index` — this wires the dimension automatically from the model spec.
- Add a startup assertion: query the index description and verify `index.dimension == 1024` before the app accepts uploads.

**Warning signs:**
- Any upsert returning a dimension mismatch error on the very first document
- Index was created manually in the Pinecone console without explicitly checking the model output dimension

**Phase to address:** Ingest Pipeline (Phase 1 / the embedding + upsert phase). Must be verified before any real document is processed.

---

### Pitfall 2: Vercel Serverless 10-Second Timeout Kills Long LLM Responses

**What goes wrong:**
A Next.js API route (Node.js runtime) proxies an SSE stream from the FastAPI backend. Vercel closes the connection after 10 seconds on the Hobby plan. For any OpenThaiGPT response longer than ~10 seconds to first/last token, the user sees a truncated or empty response.

**Why it happens:**
Vercel Serverless Functions (Node.js runtime) have a hard 10-second limit on the Hobby plan. SSE requires a persistent open connection; serverless functions cannot hold it open indefinitely. Developers assume "streaming" solves latency but miss that the function itself must complete within the timeout.

**How to avoid:**
Three valid patterns for this project:
1. **Direct backend SSE** — have the Next.js frontend call the FastAPI backend URL directly (not proxied through Next.js API routes). This bypasses Vercel entirely and requires CORS configuration on FastAPI.
2. **Edge Runtime route** — mark the Next.js API route with `export const runtime = 'edge'`. Edge Functions have a 300-second execution limit (as of March 2025). Note: Edge runtime has no Node.js APIs, so keep it as a thin proxy.
3. **Polling fallback** — POST to start a job, poll a status endpoint, retrieve result. More complex but universally compatible.

Pattern 1 (direct backend SSE) is the simplest for a single-user personal tool with no auth requirements.

**Warning signs:**
- SSE works in local development (no timeout) but responses truncate in production
- Chat responses cut off mid-sentence on Vercel
- Console shows `ERR_INCOMPLETE_CHUNKED_ENCODING` or the `EventSource` closes unexpectedly

**Phase to address:** Chat Agent (Phase 2). SSE architecture must be chosen and tested on Vercel before any other chat features are built on top of it.

---

### Pitfall 3: Next.js Response Compression Silently Breaks SSE Streaming

**What goes wrong:**
FastAPI sends a proper `text/event-stream` response, but the Next.js frontend receives all chunks at once (batched) rather than progressively. The UI "freezes" then shows the full text instantly. The stream is functionally broken even though the data is correct.

**Why it happens:**
Next.js (and its underlying server) enables `Accept-Encoding: gzip` on outgoing requests and response compression on incoming proxied responses. Gzip requires buffering the full content before compressing, which defeats streaming. This is a confirmed Next.js issue (GitHub issue #62201).

**How to avoid:**
- If using a Next.js proxy route, disable compression: add `compress: false` to `next.config.js`.
- Set response headers from FastAPI: `Cache-Control: no-cache`, `X-Accel-Buffering: no` (disables Nginx buffering on Render too).
- When calling FastAPI directly from the browser (Pattern 1 above), this issue disappears since Next.js is not involved in the response path.

**Warning signs:**
- Streaming works when calling FastAPI directly via `curl` or browser but not through the Next.js route
- Entire LLM response arrives at once after a delay equal to the full generation time
- No progressive tokens visible in browser DevTools Network > Response tab

**Phase to address:** Chat Agent (Phase 2). Must be verified immediately after SSE wiring.

---

### Pitfall 4: PDF OOM Crash on Render Free Tier (512 MB RAM)

**What goes wrong:**
A large PDF (50–200 pages with embedded images) is loaded entirely into memory using `open(path, 'rb').read()` or `pdfplumber.open(file_bytes)` on the in-memory bytes object. Render Free has 512 MB RAM. A 50-page scanned PDF with images can consume 200–400 MB during parsing. Combined with the Python process overhead (~100 MB) and any concurrent request, the process is OOM-killed with no error — the Render dyno restarts silently.

**Why it happens:**
Default usage patterns for PyMuPDF and pdfplumber accept `bytes` or file paths. Tutorials load `file.read()` into a variable before passing it to the parser. The full file is in memory plus the parsed document object simultaneously. PyMuPDF's internal MuPDF cache defaults to 256 MB maximum and does not auto-evict aggressively.

**How to avoid:**
- Write uploaded files to a temp path first (use `tempfile.NamedTemporaryFile`), then open by path — this avoids holding raw bytes + parsed document simultaneously.
- Use `fitz.open(filepath)` not `fitz.open(stream=bytes_content)` where possible; path-based open allows MuPDF to page-fault rather than load the full file.
- Process one page at a time in a loop; call `fitz.tools.store_shrink(25)` every N pages to flush the MuPDF cache.
- After processing, explicitly call `doc.close()` and `del doc`, then `fitz.tools.store_shrink(100)` to fully flush.
- Set a per-document size limit (e.g., reject files over 20 MB) with a clear user error message.
- For DOCX: `python-docx` loads into memory in one shot — acceptable for typical DOCX sizes, but apply the same size gate.

**Warning signs:**
- Render dyno shows memory usage approaching 400–450 MB in the Render dashboard
- Upload endpoint stops responding without returning an error (OOM kill)
- Works for small test PDFs but fails silently for academic PDFs with embedded figures

**Phase to address:** Ingest Pipeline (Phase 1). The file parsing code must be memory-safe from day one; retrofitting after OOM kills in production is disruptive.

---

### Pitfall 5: Tiptap SSR Hydration Mismatch in Next.js App Router

**What goes wrong:**
The Tiptap editor renders on the server during Next.js SSR, producing different HTML than the client-side render (the editor relies on browser DOM APIs). React throws a hydration error: `"Hydration failed because the initial UI does not match what was rendered on the server"`. The page crashes or shows blank content.

**Why it happens:**
Tiptap uses `ProseMirror` which accesses `window`, `document`, and DOM APIs that do not exist on the server. Next.js App Router renders components on the server by default. Developers forget to add `'use client'` or set `immediatelyRender: false`.

**How to avoid:**
- Mark the editor component file with `'use client'` at the top — this is mandatory, not optional.
- Pass `immediatelyRender: false` in the `useEditor` hook options. This prevents any server-side render attempt.
- Do not mix `useEditor` and `EditorProvider` — use exactly one pattern.
- Example:
  ```tsx
  'use client'
  const editor = useEditor({
    extensions: [...],
    content: initialContent,
    immediatelyRender: false,
  })
  ```

**Warning signs:**
- Hydration error in browser console referencing Tiptap or ProseMirror
- White flash on page load followed by editor appearing (partial hydration failure)
- SSR works fine locally but breaks on Vercel (stricter SSR enforcement)

**Phase to address:** Rich Text Editor (Phase 3). Must be the first thing verified when scaffolding the Tiptap component.

---

### Pitfall 6: Tiptap Editor State Decoupled From React State — AI Insertions Appear to Fail

**What goes wrong:**
When the AI agent returns text to insert into the editor, the developer uses React `setState` to update a string, expecting the editor to reflect it. The editor does not update because Tiptap manages its own internal ProseMirror document — it is not controlled by React state. The reverse is also a problem: reading `editor.getText()` in a stale closure captures old content.

**Why it happens:**
Tiptap is fundamentally different from a standard React `<textarea>`. It maintains its own state machine (ProseMirror transactions). Developers familiar with controlled inputs try to bind `value` and `onChange` directly to React state — this pattern does not exist in Tiptap.

**How to avoid:**
- Use Tiptap's imperative command API for AI insertions: `editor.chain().focus().insertContentAt(position, aiText).run()`.
- For reading content before sending to AI: `editor.getHTML()` or `editor.getJSON()` — call these inside event handlers, not inside stale closures.
- For highlighted text selection: use `editor.state.selection` and `editor.state.doc.textBetween(from, to)`.
- Do NOT keep a parallel `useState` string that mirrors editor content unless you need it for a specific purpose (e.g., form submission) — keep it derived, not duplicated.
- Subscribe to editor changes via `useEditorState` hook with a selector, not by catching `onUpdate` and copying to React state.

**Warning signs:**
- AI-inserted text appears in console logs but not in the editor
- Highlighted text sent to AI is empty or stale
- Re-renders spike in React DevTools on every keystroke (editor state copied to React state on every change)

**Phase to address:** Rich Text Editor + AI Integration (Phase 3/4). Architecture decision must be made during initial editor scaffolding.

---

### Pitfall 7: RAG Chunking Breaks Thai Sentences at Word Boundaries (No Spaces in Thai)

**What goes wrong:**
Thai text has no spaces between words — sentence boundaries are detected by context and particle patterns. `RecursiveCharacterTextSplitter` with default English separators (`["\n\n", "\n", " ", ""]`) splits at whitespace. With Thai, the whitespace fallback is rarely triggered, so the splitter falls back to fixed character counts mid-sentence. Context is severed at arbitrary points, producing poor retrieval quality.

**Why it happens:**
All major chunking libraries (LangChain, LlamaIndex) default to English/Latin-script separators. Thai tokenization requires either a dedicated tokenizer (`pythainlp`) or a character-count-based approach with Thai-aware sentence boundary detection. Most RAG tutorials demonstrate with English documents.

**How to avoid:**
- Use character-count chunking (not token-count, since BPE tokenizers can over-tokenize Thai) at 800–1200 characters with 150–200 character overlap — characters are uniform in Thai regardless of word boundaries.
- Include Thai-specific separators: `["。", "，", "\n", " "]` → add `["๚", "๛", "\n"]` (Thai end-of-sentence markers) before the generic separators.
- Alternatively, use `pythainlp.tokenize.sent_tokenize()` as a pre-pass to split into Thai sentences before character chunking.
- The `multilingual-e5-large` model caps at 507 input tokens; a 1000-character Thai passage is typically 300–500 BPE tokens, safely within limits.

**Warning signs:**
- Retrieval surfaces chunks that start or end mid-word with no semantic coherence
- Query "อะไรคือ X" returns chunks about Y because the boundary cut split an answer about X and Y
- Embedding similarity scores are consistently low even for directly relevant queries

**Phase to address:** Ingest Pipeline (Phase 1). The chunking strategy must be decided before any documents are embedded — re-chunking requires deleting and re-upserting all vectors.

---

### Pitfall 8: Metadata Exceeds 40 KB Pinecone Limit — Upsert Silent Failure

**What goes wrong:**
The AI-generated summary for a long document is stored verbatim in the Pinecone vector metadata. Pinecone enforces a 40 KB metadata size limit per vector. Upsert silently fails or returns an error for that chunk. The document appears ingested (no exception raised to the user) but is never retrievable.

**Why it happens:**
The project design stores `title` and `summary` in metadata for citation purposes. A comprehensive LLM-generated summary of a 50-page paper can exceed 40 KB. Developers do not truncate summaries before storage.

**How to avoid:**
- Truncate the summary field to a maximum of 500 characters (or ~300 tokens) before storing in metadata. The full summary is for display only — store it in a separate lightweight datastore (e.g., a JSON file or SQLite on the backend, keyed by document ID).
- Keep metadata to: `{doc_id, title, summary_short, source_type, chunk_index, total_chunks}`.
- Add a pre-upsert assertion: `assert len(json.dumps(metadata).encode()) < 38000` and log a warning if triggered.

**Warning signs:**
- Document shows in the sidebar list but returns zero chunks in retrieval
- Pinecone upsert returns `metadata size exceeds the limit` error for some chunks but not all
- Inconsistent retrieval — some queries hit the document, others don't (only some chunks succeeded)

**Phase to address:** Ingest Pipeline (Phase 1). Define the metadata schema with size constraints before any upsert code is written.

---

### Pitfall 9: OpenThaiGPT `<think>` Tags Not Streamed Consistently — Frontend Parse Breaks

**What goes wrong:**
The project requirement calls for displaying the AI's `<think></think>` reasoning separately above the chat bubble. With streaming SSE, `<think>` and `</think>` tags may arrive split across multiple chunks (e.g., one chunk ends with `<thi`, the next starts with `nk>`). Naive string matching on each individual chunk fails to detect the tag boundaries. The reasoning block is displayed as raw text or dropped entirely.

**Why it happens:**
SSE delivers tokens incrementally. Tag delimiters are multiple characters. A simple `chunk.includes('<think>')` check only works if the entire tag lands in one chunk.

**How to avoid:**
- Accumulate a buffer on the frontend; do not process chunks in isolation.
- Use a state machine: track whether currently inside `<think>...</think>` block using a running boolean. Append each incoming token to a buffer and scan the buffer for opening/closing tags.
- Alternatively, parse the full response on the backend after generation completes and emit two SSE events: one `event: thinking` and one `event: answer`. This is simpler and more robust for a non-collaborative single-user tool.

**Warning signs:**
- Reasoning section shows `<think>` as visible text in the UI
- Reasoning block appears intermittently — works for short responses, breaks for long ones
- Console logs show the split tag across two consecutive SSE message payloads

**Phase to address:** Chat Agent (Phase 2). The `<think>` parsing strategy must be decided when designing the SSE message format.

---

### Pitfall 10: Pinecone Inference API 429 Rate Limit During Bulk Ingestion

**What goes wrong:**
A user uploads multiple large documents in sequence. The ingest pipeline sends every chunk to Pinecone Inference API for embedding in a tight loop without delay. The API returns `429 TOO_MANY_REQUESTS` after 100 requests/second or 2,000 requests/minute. Chunks after the rate limit hit are not embedded and not upserted — silently lost.

**Why it happens:**
A 100-page document chunked at 800 characters produces approximately 150–300 chunks. Multiple documents in sequence can easily burst past the rate limit. No retry logic is implemented in a naive implementation.

**How to avoid:**
- Implement exponential backoff retry: on 429, wait 1s, 2s, 4s (max 3 retries). Use `tenacity` library in Python.
- Batch embed: Pinecone Inference API accepts batch embed requests — send 50–100 chunks per API call rather than one chunk per call.
- Process document ingestion as a background task (FastAPI `BackgroundTasks`) and report completion via polling or SSE, rather than blocking the HTTP response.

**Warning signs:**
- Ingestion of the first document succeeds; subsequent documents have fewer chunks retrieved than expected
- Pinecone API logs show 429 responses
- Upload endpoint times out on large documents

**Phase to address:** Ingest Pipeline (Phase 1). Retry logic and batch embedding must be in the initial implementation.

---

## Technical Debt Patterns

| Shortcut | Immediate Benefit | Long-term Cost | When Acceptable |
|----------|-------------------|----------------|-----------------|
| Store full summary in Pinecone metadata | Simpler code, no separate DB | 40 KB limit causes silent upsert failures | Never — truncate before upsert |
| Load entire PDF into memory before parsing | Simpler code | OOM crash on Render Free for large files | Never for production |
| Proxy SSE through Next.js API route (Node.js runtime) | No CORS config needed | Vercel 10s timeout kills long responses | Never for LLM streaming |
| Fixed 512-token English chunking for Thai text | Familiar defaults | Thai sentences split arbitrarily, poor retrieval | Never — use character-based chunking |
| No retry on Pinecone embed calls | Less code | Bulk ingestion silently drops chunks on 429 | Never for ingest paths |
| Mirror editor content to React state on every keystroke | Feels "React-idiomatic" | Unnecessary re-renders, stale closure bugs | Never — use Tiptap command API instead |

---

## Integration Gotchas

| Integration | Common Mistake | Correct Approach |
|-------------|----------------|------------------|
| Pinecone Inference API | Create index with dimension 1536 (OpenAI default) | Use `create_index_for_model` or explicitly pass `dimension=1024` |
| Pinecone upsert | Store raw LLM summary string in metadata | Truncate summary to ≤500 chars; store full summary in local file/DB |
| OpenThaiGPT HTTP | Use `requests` synchronous call inside an async FastAPI route | Use `httpx.AsyncClient` with `stream=True` for async SSE forwarding |
| OpenThaiGPT HTTP | Assume UTF-8 in body without setting header | Always set `Content-Type: application/json; charset=utf-8` and `Accept-Charset: utf-8` |
| FastAPI SSE | Return `StreamingResponse` from a synchronous generator | Use `async def` generator with `yield`; never block the event loop |
| Next.js + FastAPI SSE proxy | Route through Next.js API route on Node runtime | Call FastAPI directly from browser, or use `export const runtime = 'edge'` |
| Next.js compression | Default compression enabled | Set `compress: false` in `next.config.js` if proxying SSE through Next.js |
| Tiptap + Next.js | Render editor in a Server Component | Mark component `'use client'` and set `immediatelyRender: false` |
| Tiptap AI insertion | `setState(aiText)` expecting editor to update | Use `editor.chain().focus().insertContentAt(pos, text).run()` |
| PyMuPDF | `doc = fitz.open(stream=file.read())` | Write to tempfile first; `fitz.open(tmppath)`; call `doc.close()` after |

---

## Performance Traps

| Trap | Symptoms | Prevention | When It Breaks |
|------|----------|------------|----------------|
| Embedding each chunk individually (1 API call per chunk) | Ingestion is slow; 429 rate limits | Batch up to 96 chunks per Pinecone embed call | At >50 chunks (1 medium document) |
| Synchronous PDF parsing blocking FastAPI event loop | All concurrent requests stall during upload | Run parsing in `asyncio.run_in_executor` (thread pool) | First concurrent user |
| Tiptap re-renders on every editor transaction | UI lag, especially with large documents | Isolate editor in its own component; use `useEditorState` with selector | Documents > ~5,000 words |
| No Pinecone namespace isolation per document | Cannot delete a single document's vectors; must delete all | Store `doc_id` in metadata; use `delete_by_metadata_filter` | At >10 documents |

---

## Security Mistakes

| Mistake | Risk | Prevention |
|---------|------|------------|
| Hardcoding OpenThaiGPT API key in source | Key leaked in git history, accessible to anyone who clones the repo | Load from `.env` only; add `.env` to `.gitignore` from project initialization |
| Hardcoding Pinecone API key | Same as above | Same as above |
| No file type validation on upload | User uploads `.exe` or malicious file disguised as PDF | Validate MIME type server-side using `python-magic`, not just file extension |
| No file size limit on upload | OOM crash from intentionally large file | Enforce max file size in FastAPI (e.g., 20 MB) before parsing begins |
| CORS wildcard `*` on FastAPI for convenience | Any site can call your backend if it ever becomes semi-public | Restrict CORS to the Vercel frontend URL only |

---

## UX Pitfalls

| Pitfall | User Impact | Better Approach |
|---------|-------------|-----------------|
| No upload progress feedback during long ingestion | User thinks app is broken and refreshes, cancelling the process | Stream ingestion status via SSE: "Extracting text... Chunking... Embedding 23/47 chunks... Done" |
| Displaying raw `<think>` tags in chat | Confusing, feels broken | Parse reasoning out of stream; display in a collapsible "Reasoning" section |
| No citation section in chat response | User cannot verify which document was used | Always include source document titles as a "Sources" section below each response |
| Error message "500 Internal Server Error" on OOM | User has no idea what went wrong | Catch `MemoryError` / Render kill signal; return `413 Payload Too Large` with a Thai-language message |
| Editor AI insertion replacing all content instead of inserting at cursor | User loses their draft | Use `editor.chain().focus().insertContentAt(editor.state.selection.anchor, text).run()` |

---

## "Looks Done But Isn't" Checklist

- [ ] **Ingest pipeline:** Upload returns success — verify the document is actually retrievable via a test query before calling it done
- [ ] **Embeddings:** Pinecone upsert returns no error — verify `index.describe_index_stats()` shows the expected vector count increase
- [ ] **Chat SSE:** Streaming works locally — verify it works on Vercel production (timeout behavior differs from local dev)
- [ ] **Thai chunking:** Chunks are created — verify chunk text is semantically coherent Thai sentences, not mid-word cuts
- [ ] **Document deletion:** UI shows document removed — verify `delete_by_metadata_filter({doc_id: id})` actually removes all chunks (check vector count)
- [ ] **Tiptap AI insertion:** Text appears in editor — verify it inserts at the correct cursor position, not at the document start
- [ ] **`<think>` parsing:** Reasoning displays — verify it handles the tag split across SSE chunks (test with a long response that forces multi-chunk delivery)
- [ ] **Memory safety:** Upload works for test PDFs — verify with a 20-page scanned PDF (embedded images) on Render Free tier, watching memory in the dashboard

---

## Recovery Strategies

| Pitfall | Recovery Cost | Recovery Steps |
|---------|---------------|----------------|
| Wrong Pinecone index dimension | HIGH | Delete index, recreate with `dimension=1024`, re-ingest all documents |
| OOM crash in production | MEDIUM | Fix parsing code, redeploy; no data loss (Pinecone is persistent) |
| All chunks missing from a document due to 429 | MEDIUM | Re-ingest that document; implement retry before re-running |
| Thai text chunked incorrectly (poor retrieval) | HIGH | Delete all vectors, re-chunk with corrected strategy, re-embed, re-upsert |
| Metadata over 40 KB causing silent upsert failures | MEDIUM | Fix schema, re-ingest affected documents; identify via `describe_index_stats` comparison |
| SSE timeout on Vercel | LOW | Change architecture to direct-fetch or edge runtime; no data loss |

---

## Pitfall-to-Phase Mapping

| Pitfall | Prevention Phase | Verification |
|---------|------------------|--------------|
| Pinecone dimension mismatch | Phase 1 — Ingest Pipeline | Startup assertion checks `index.dimension == 1024` |
| PDF OOM on Render Free | Phase 1 — Ingest Pipeline | Upload a 20-page scanned PDF on deployed Render; verify RAM stays below 400 MB |
| Thai chunking semantic breakage | Phase 1 — Ingest Pipeline | Manual inspection of 10 chunks from a Thai document; confirm no mid-word cuts |
| Metadata exceeds 40 KB | Phase 1 — Ingest Pipeline | Pre-upsert size assertion passes for a long summary document |
| Pinecone 429 during bulk ingestion | Phase 1 — Ingest Pipeline | Ingest 5 documents in sequence; verify all chunks are retrievable |
| Vercel SSE timeout | Phase 2 — Chat Agent | Deploy to Vercel, send a query that takes >10s; verify full response arrives |
| Next.js compression kills SSE | Phase 2 — Chat Agent | DevTools Network tab shows progressive tokens, not a single batch response |
| `<think>` tag split across chunks | Phase 2 — Chat Agent | Long response test; verify reasoning section renders correctly with no raw tag text |
| Tiptap SSR hydration error | Phase 3 — Rich Text Editor | First deploy to Vercel; no hydration errors in browser console |
| Tiptap React state decoupling | Phase 3/4 — Editor AI Integration | AI insertion test: result appears at cursor, not at document start |

---

## Sources

- Pinecone official docs — multilingual-e5-large model spec: https://docs.pinecone.io/models/multilingual-e5-large
- Pinecone official docs — quotas and rate limits: https://docs.pinecone.io/reference/quotas-and-rate-limits
- Pinecone community — dimension mismatch errors: https://community.pinecone.io/t/vector-dimension-does-not-match-the-dimension-of-the-index/978
- Pinecone community — metadata size limit: https://community.pinecone.io/t/metadata-problem/2831
- Tiptap official docs — Next.js install guide: https://tiptap.dev/docs/editor/getting-started/install/nextjs
- Tiptap official docs — performance guide: https://tiptap.dev/docs/guides/performance
- Tiptap GitHub issue — SSR hydration: https://github.com/ueberdosis/tiptap/issues/5856
- Liveblocks Tiptap best practices guide: https://liveblocks.io/docs/guides/tiptap-best-practices-and-tips
- Vercel community — SSE timeout: https://community.vercel.com/t/sse-requests-timing-out/7964
- Vercel changelog — Edge Function execution limit 300s (March 2025): https://vercel.com/changelog/new-execution-duration-limit-for-edge-functions
- Next.js GitHub issue — streaming compression: https://github.com/vercel/next.js/issues/62201
- Next.js GitHub discussion — SSE in API routes: https://github.com/vercel/next.js/discussions/48427
- PyMuPDF docs — memory tools: https://pymupdf.readthedocs.io/en/latest/tools.html
- Pinecone learn — chunking strategies: https://www.pinecone.io/learn/chunking-strategies/
- Stack Overflow blog — chunking pitfalls: https://stackoverflow.blog/2024/12/27/breaking-up-is-hard-to-do-chunking-in-rag-applications/
- DEV Community — dimension mismatch resolution: https://dev.to/hijazi313/resolving-vector-dimension-mismatches-in-ai-workflows-47m

---
*Pitfalls research for: Thai RAG Research Assistant (Wijaiwai)*
*Researched: 2026-03-23*
