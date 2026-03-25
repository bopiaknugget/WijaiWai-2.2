# Phase 3: rag-chat-pipeline - Context

**Gathered:** 2026-03-24
**Status:** Ready for planning

<domain>
## Phase Boundary

Build `services/rag.py` (RAG query service: embed → retrieve → augment → stream) and `components/chat_panel.py` (right column chat UI: st.chat_input, st.write_stream, think-tag expander, citations, token count). Phase 3 covers the full end-to-end chat flow only — editor AI actions are Phase 4.

</domain>

<decisions>
## Implementation Decisions

### Streaming approach
- Use real token streaming: `requests.post(..., stream=True)` with `"stream": True` in the payload
- `rag.py` returns a Python generator that yields text tokens as they arrive from OpenThaiGPT SSE
- The generator handles think-tag buffering internally (state machine) — think-tag content is buffered and NOT yielded to the UI; it is returned separately after the stream completes
- `st.write_stream()` in chat_panel.py consumes the generator for token-by-token display

### Think-tag display
- `st.expander("ความคิด")` appears **before** the response bubble (above the assistant chat message)
- Collapsed by default (`expanded=False`)
- Think-tag content (captured during streaming) is displayed inside the expander after streaming completes
- Streaming generator must buffer `<think>...</think>` content using a state machine — tags may span multiple SSE chunks; buffer until closing `</think>` is seen, never yield think-tag content to the UI stream

### No-document behavior
- When zero documents are in the knowledge base (empty Pinecone), the RAG service **warns and answers from AI knowledge**
- Warning prefix prepended to response: `"⚠️ หมายเหตุ: ไม่พบเอกสารในฐานข้อมูล — ตอบจากความรู้ทั่วไปของ AI"`
- System prompt adjusted to omit retrieval context when doc_list is empty

### Citation format
- Each AI response includes a citations section below the chat bubble
- Citation per retrieved chunk: `[ชื่อเอกสาร] — chunk N/M`
- Displayed as a numbered list using `st.caption()` or `st.markdown()` with muted styling
- Deduplicate by doc_id — if multiple chunks from the same doc, show once with range (e.g., chunk 2–4/10)
- Source_type badge NOT included in citations (keep it simple per user request)

### Token usage
- Shown as `st.caption()` below each AI response: `"Tokens: {prompt_tokens} input / {completion_tokens} output"`
- Extracted from `data["usage"]` in the streaming response's final chunk (or from the non-streamed summary chunk)

### Claude's Discretion
- Exact SSE chunk parsing logic (handle `data: ` prefix, `[DONE]` sentinel)
- Retry behavior on 429 (can reuse tenacity pattern from ingest.py)
- Max tokens for RAG responses (suggested: 2048)
- Temperature for RAG responses (suggested: 0.3)

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### API call pattern
- `content_generator.py.example` — Canonical OpenThaiGPT call pattern: `"apikey"` header, `"/model"` model, `requests.post`, think-tag regex `_THINK_RE`, response parsing
- `.env.example` — All credentials (OPENTHAIGPT_API_KEY, OPENTHAIGPT_URL, PINECONE_API_KEY, PINECONE_INDEX_NAME)
- `CLAUDE.md` — Hard constraints: no OpenAI SDK, sync requests, "apikey" header, Pinecone Inference API only

### Existing services (reuse directly)
- `backend/core/pinecone_client.py` — Pinecone singleton, `get_index()` — use `pc.inference.embed()` for query embedding
- `backend/core/config.py` — Settings pattern (OPENTHAIGPT_URL, OPENTHAIGPT_API_KEY, PINECONE_INDEX_NAME)
- `backend/services/ingest.py` — Reference for Pinecone embed/upsert pattern

### Requirements
- `.planning/REQUIREMENTS.md` — REQ-017 through REQ-025 (all Chat Agent requirements)

### App shell integration
- `app.py` — `col_chat` placeholder at bottom; `chat_panel.py` renders into `with col_chat:`
- `components/upload_panel.py` — Pattern for component render function structure

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `content_generator.py.example` `_THINK_RE`: `re.compile(r'<think>.*?</think>', re.DOTALL)` — reuse this regex pattern for post-stream cleanup; for streaming, implement a stateful buffer instead
- `backend/core/pinecone_client.py` `get_index()`: returns the Pinecone index — call `index.query()` with embedded vector for retrieval
- `backend/services/summary.py`: shows the OpenThaiGPT payload shape (`model`, `messages`, `max_tokens`, `temperature`, `stream`) — rag.py follows same shape but with `stream: True`
- `components/upload_panel.py`: established pattern for component render functions — `chat_panel.py` follows same structure

### Established Patterns
- `"apikey"` header (NOT `Authorization: Bearer`) — locked in content_generator.py.example and summary.py
- `"/model"` as the model name string — locked
- `st.session_state` for cross-rerun persistence — `chat_messages` list of `{role, content, citations, think, tokens}`
- Late imports inside functions to avoid Pinecone SDK init at module load time (established in upload_panel.py)

### Integration Points
- `app.py` `with col_chat:` — import and call `render_chat_panel()` from `components/chat_panel.py`
- `st.session_state.doc_list` — read to determine if knowledge base is empty (no-document warning logic)
- `st.session_state.chat_messages` — initialized on first run; persists within session

</code_context>

<specifics>
## Specific Ideas

- Think-tag expander shows BEFORE the response bubble (not after) — this matches a "reasoning first" UX
- Citations format: `[Document Title] — chunk N/M` as a numbered list
- No-document warning uses Thai language: `"⚠️ หมายเหตุ: ไม่พบเอกสารในฐานข้อมูล — ตอบจากความรู้ทั่วไปของ AI"`

</specifics>

<deferred>
## Deferred Ideas

- None — discussion stayed within phase scope

</deferred>

---

*Phase: 03-rag-chat-pipeline*
*Context gathered: 2026-03-24*
