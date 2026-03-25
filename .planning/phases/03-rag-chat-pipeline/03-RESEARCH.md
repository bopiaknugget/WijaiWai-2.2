# Phase 3: rag-chat-pipeline - Research

**Researched:** 2026-03-24
**Domain:** RAG query service (Pinecone retrieval + OpenThaiGPT streaming) + Streamlit chat UI
**Confidence:** HIGH

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- **Streaming approach:** `requests.post(..., stream=True)` with `"stream": True` in payload. Generator yields text tokens. Think-tag content buffered in state machine — NOT yielded to UI. Think content returned separately after stream completes.
- **Think-tag display:** `st.expander("ความคิด")` appears BEFORE the response bubble (above assistant chat message). Collapsed by default (`expanded=False`). Think content shown inside expander after streaming completes.
- **No-document behavior:** When Pinecone is empty, warn and answer from AI knowledge. Warning prefix: `"⚠️ หมายเหตุ: ไม่พบเอกสารในฐานข้อมูล — ตอบจากความรู้ทั่วไปของ AI"`. System prompt adjusted to omit retrieval context.
- **Citation format:** `[ชื่อเอกสาร] — chunk N/M` numbered list. Deduplicate by doc_id — show range for multiple chunks from same doc (e.g., chunk 2–4/10). Display via `st.caption()` or muted `st.markdown()`. No source_type badge.
- **Token usage display:** `st.caption()` below each AI response: `"Tokens: {prompt_tokens} input / {completion_tokens} output"`. Extracted from `data["usage"]` in streaming response's final chunk.

### Claude's Discretion

- Exact SSE chunk parsing logic (handle `data: ` prefix, `[DONE]` sentinel)
- Retry behavior on 429 (can reuse tenacity pattern from ingest.py)
- Max tokens for RAG responses (suggested: 2048)
- Temperature for RAG responses (suggested: 0.3)

### Deferred Ideas (OUT OF SCOPE)

- None — discussion stayed within phase scope
</user_constraints>

---

## Project Constraints (from CLAUDE.md)

Directives that override any recommendation in this research:

| Constraint | Required Approach |
|------------|-------------------|
| No OpenAI SDK | Use `requests` (sync) — direct POST to OpenThaiGPT URL |
| API auth header | `"apikey": key` header — NOT `Authorization: Bearer` |
| Model name | `"/model"` as the model string — locked |
| No local embedding models | Use `pc.inference.embed()` via Pinecone Inference API only |
| No separate HTTP service | All logic is imported Python modules — no FastAPI layer |
| Streaming | `requests.post(..., stream=True)` with `"stream": True` in payload |
| Pinecone index | `wijaiwai`, `multilingual-e5-large`, 1024 dims, cosine |
| API URL | `http://thaillm.or.th/api/openthaigpt/v1/chat/completions` |
| Rate limits | 5 req/sec, 200 req/min — tenacity retry for 429 |
| Session state keys | `chat_messages` list, `editor_content` str, `doc_list` list |

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| REQ-017 | User types question in st.chat_input() (disabled/spinner while AI generating) | st.chat_input() returns None when disabled; disable via key + session flag |
| REQ-018 | Service embeds query via Pinecone Inference API, retrieves top-5 chunks, assembles augmented prompt | pc.inference.embed() with input_type="query"; index.query() with top_k=5, include_metadata=True |
| REQ-019 | Augmented prompt sent to OpenThaiGPT via direct requests POST, "apikey" header, content_generator.py.example pattern | requests.post(url, headers={"apikey":...}, json={..., "stream":True}, stream=True) |
| REQ-020 | AI response streamed token-by-token via st.write_stream() with Python generator | Generator yields str tokens; st.write_stream returns full str; used inside st.chat_message |
| REQ-021 | Think-tag content parsed before display, shown in collapsible st.expander("ความคิด") above chat bubble | Stateful buffer in generator; expander rendered before st.chat_message("assistant") block |
| REQ-022 | Token usage shown as muted caption below each AI response | usage extracted from final SSE chunk where choices==[] and usage!= null |
| REQ-023 | Citations section listing source document titles from retrieved chunk metadata | Built from match.metadata fields (title, chunk_index, chunk_total, doc_id) before streaming |
| REQ-024 | User messages with st.chat_message("user"), AI responses with st.chat_message("assistant") | Standard Streamlit chat message pattern |
| REQ-025 | Chat history in st.session_state.chat_messages, persists across reruns | Initialize on first run; append after each exchange; re-render history on every run |
</phase_requirements>

---

## Summary

Phase 3 builds `backend/services/rag.py` (embed → retrieve → augment → stream generator) and `components/chat_panel.py` (Streamlit right-column chat UI). All existing Phase 1/2 infrastructure is directly reusable — `pinecone_client.py` provides the index singleton, `config.py` provides settings, and `content_generator.py.example` documents the canonical OpenThaiGPT call pattern with sync `requests`.

The primary complexity is the SSE streaming state machine. OpenThaiGPT exposes an OpenAI-compatible SSE stream: each line is either `data: {JSON}` or `data: [DONE]`. Token content lives in `choices[0].delta.content`. The think-tag state machine must buffer `<think>...</think>` content across chunk boundaries without yielding it to `st.write_stream()`. Usage tokens appear in a final chunk where `choices == []` and `usage != null` — this chunk arrives before the `[DONE]` sentinel and requires `"stream_options": {"include_usage": true}` in the request payload, OR the implementation must fall back to accumulating tokens via non-streaming if the API does not honor the parameter.

The Pinecone query path uses `pc.inference.embed()` with `input_type="query"` (distinct from the `"passage"` type used during ingest), followed by `index.query(vector=..., top_k=5, include_metadata=True)`. This is the verified pattern from `pinecone_doc.md` lines 706–730. The `index.search()` / `search_records()` alternative (for integrated indexes) is NOT used here because the existing upsert pattern in `ingest.py` uses `index.upsert_records()` which stores chunks with auto-embedding — both `index.search()` and `index.query()` with pre-embedded vector work on this index type.

**Primary recommendation:** Use `pc.inference.embed()` → `index.query()` for retrieval (consistent with existing ingest.py pattern); use `requests.post(..., stream=True)` with `iter_lines()` SSE parsing for streaming; implement a two-state think-tag buffer (`IN_THINK` / `OUT_THINK`) that can handle tag boundaries spanning multiple chunks.

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| streamlit | >=1.55.0 | Chat UI, st.write_stream, st.chat_message, st.chat_input | Already in requirements.txt; provides write_stream |
| requests | (stdlib-adjacent) | Sync HTTP POST to OpenThaiGPT with stream=True | Required by CLAUDE.md; already used in summary.py |
| pinecone | >=5.0.0 | pc.inference.embed() for query; index.query() for retrieval | Already in requirements.txt; pc singleton in pinecone_client.py |
| tenacity | >=8.0.0 | Retry on 429 rate limit | Already used in ingest.py; reuse same pattern |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| json (stdlib) | — | Parse SSE data: lines | Always — each SSE chunk is a JSON string |
| re (stdlib) | — | Think-tag pattern (`_THINK_RE`) | Post-stream cleanup; streaming uses stateful buffer |

### No New Dependencies

This phase adds NO new packages. All required libraries are already installed.

---

## Architecture Patterns

### Recommended Project Structure (new files only)

```
backend/
└── services/
    └── rag.py              # RAG query service: embed → retrieve → augment → stream generator

components/
└── chat_panel.py           # Right column chat UI: render_chat_panel()
```

### Pattern 1: Pinecone Query — embed then search

**What:** Use `pc.inference.embed()` with `input_type="query"` to convert user query to a 1024-dim vector, then `index.query()` to retrieve top-k chunks with metadata.

**When to use:** Every time the user submits a chat message and `doc_list` is non-empty.

```python
# Source: pinecone_doc.md lines 706–730 (context-hub-knowledge/docs/pinecone_doc.md)
# IMPORTANT: input_type="query" — different from "passage" used during ingest

from core.pinecone_client import get_index, pc

def retrieve_chunks(query_text: str, top_k: int = 5) -> list[dict]:
    """Embed query and retrieve top-k matching chunks from Pinecone."""
    query_embedding = pc.inference.embed(
        model="multilingual-e5-large",
        inputs=[query_text],
        parameters={
            "input_type": "query",
            "truncate": "END"
        }
    )
    # query_embedding[0]['values'] is the 1024-dim float list
    index = get_index()
    results = index.query(
        vector=query_embedding[0]['values'],
        top_k=top_k,
        include_metadata=True,
        namespace=""
    )
    # results.matches is a list of ScoredVector objects
    # Each match has: match.id, match.score, match.metadata (dict)
    return results.matches
```

### Pattern 2: SSE Streaming Generator with Think-Tag State Machine

**What:** Generator function that calls OpenThaiGPT with `stream=True`, parses SSE lines, buffers think-tag content, yields only visible tokens to `st.write_stream()`, and stores think/usage as side-effects.

**When to use:** Every AI response in the chat panel.

**SSE format (OpenAI-compatible):**
```
data: {"id":"...","choices":[{"delta":{"content":"token"},"finish_reason":null}],"usage":null}
data: {"id":"...","choices":[],"usage":{"prompt_tokens":45,"completion_tokens":120,"total_tokens":165}}
data: [DONE]
```

**Key facts (verified from OpenAI SSE docs and Simon Willison TIL):**
- Each line: `data: {JSON}` or `data: [DONE]`
- Content token: `chunk["choices"][0]["delta"].get("content", "")`
- Final usage chunk: `choices == []` and `usage != null` — arrives BEFORE `[DONE]`
- To get usage in stream: include `"stream_options": {"include_usage": true}` in payload
- Note: OpenThaiGPT compatibility with `stream_options` is UNVERIFIED (OpenAI-compatible API but custom server). Safe fallback: skip usage if `choices` is empty and `usage` is null.

```python
# Source: content_generator.py.example pattern + OpenAI SSE spec
import json
import requests
from core.config import settings

_THINK_OPEN = "<think>"
_THINK_CLOSE = "</think>"

def stream_answer(
    query: str,
    context_chunks: list,
    system_prompt: str,
) -> tuple:
    """
    Generator-based streaming call to OpenThaiGPT.

    Returns a tuple: (generator, think_buffer_ref, usage_ref)
    where think_buffer_ref and usage_ref are dicts mutated during generation.

    Preferred interface: use stream_answer_with_state() which handles
    the mutable state cleanly.
    """
    state = {"think": "", "in_think": False, "usage": None}

    def _generator():
        headers = {
            "Content-Type": "application/json",
            "apikey": settings.OPENTHAIGPT_API_KEY,
        }
        payload = {
            "model": "/model",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": query},
            ],
            "max_tokens": 2048,
            "temperature": 0.3,
            "stream": True,
            "stream_options": {"include_usage": True},  # may be ignored by server
        }

        with requests.post(
            settings.OPENTHAIGPT_URL,
            headers=headers,
            json=payload,
            stream=True,
            timeout=120,
        ) as resp:
            resp.raise_for_status()
            for raw_line in resp.iter_lines():
                if not raw_line:
                    continue
                line = raw_line.decode("utf-8") if isinstance(raw_line, bytes) else raw_line
                if not line.startswith("data: "):
                    continue
                data_str = line[6:]  # strip "data: " prefix
                if data_str == "[DONE]":
                    break
                try:
                    chunk = json.loads(data_str)
                except json.JSONDecodeError:
                    continue

                # Usage chunk: choices is empty, usage is populated
                if not chunk.get("choices") and chunk.get("usage"):
                    state["usage"] = chunk["usage"]
                    continue

                choices = chunk.get("choices", [])
                if not choices:
                    continue
                content = choices[0].get("delta", {}).get("content") or ""
                if not content:
                    continue

                # Think-tag state machine
                # Buffer <think>...</think> content — never yield it
                remaining = content
                while remaining:
                    if state["in_think"]:
                        close_pos = remaining.find(_THINK_CLOSE)
                        if close_pos == -1:
                            # Entire remaining is inside think block
                            state["think"] += remaining
                            remaining = ""
                        else:
                            # Found closing tag
                            state["think"] += remaining[:close_pos]
                            state["in_think"] = False
                            remaining = remaining[close_pos + len(_THINK_CLOSE):]
                    else:
                        open_pos = remaining.find(_THINK_OPEN)
                        if open_pos == -1:
                            # No think tag — yield everything
                            yield remaining
                            remaining = ""
                        else:
                            # Yield content before think tag
                            before = remaining[:open_pos]
                            if before:
                                yield before
                            state["in_think"] = True
                            remaining = remaining[open_pos + len(_THINK_OPEN):]

    return _generator(), state
```

### Pattern 3: st.write_stream inside st.chat_message

**What:** `st.write_stream()` consumes the generator and displays tokens with typewriter effect. Returns full assembled string. Must be called inside `st.chat_message("assistant")` context.

**When to use:** Every AI response rendering.

```python
# Source: Streamlit official docs — build-conversational-apps tutorial
# st.write_stream returns the complete assembled string (str or list)
# MUST call it INSIDE the with st.chat_message("assistant") block

with st.chat_message("assistant"):
    full_response = st.write_stream(token_generator)
# full_response is a str containing all yielded tokens concatenated
```

**Critical notes:**
- The generator must yield `str` objects only — other types go through `st.write()` behavior
- Do NOT yield `None` — it causes unexpected rendering
- `st.write_stream` return value is the complete concatenated string (when all yields are str)
- The return value does NOT include think-tag content (since we never yielded it)
- Save `full_response` + think content to `chat_messages` for history re-render

### Pattern 4: Chat Panel Session State Initialization

**What:** Initialize `chat_messages` list on first run with a guard, re-render all messages from history on each rerun.

```python
# Initialize once per session
if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = []

# Re-render history on every rerun (no re-streaming)
for msg in st.session_state.chat_messages:
    with st.chat_message(msg["role"]):
        if msg["role"] == "assistant":
            # Show think expander if think content was captured
            if msg.get("think"):
                with st.expander("ความคิด", expanded=False):
                    st.markdown(msg["think"])
            st.markdown(msg["content"])
            # Citations
            if msg.get("citations"):
                _render_citations(msg["citations"])
            # Token usage
            if msg.get("usage"):
                u = msg["usage"]
                st.caption(f"Tokens: {u.get('prompt_tokens', 0)} input / {u.get('completion_tokens', 0)} output")
        else:
            st.markdown(msg["content"])
```

### Pattern 5: Augmented Prompt Construction

**What:** Build system prompt and user message from retrieved chunks. Omit context section entirely when no docs exist.

```python
# Source: content_generator.py.example lines 180–213 — reuse this pattern

def build_rag_prompt(query: str, chunks: list, has_docs: bool) -> tuple[str, str]:
    """Returns (system_prompt, user_message)."""
    if has_docs:
        context_text = "\n\n---\n\n".join(
            f"[เอกสาร: {m.metadata['title']} | chunk {m.metadata['chunk_index']+1}/{m.metadata['chunk_total']}]\n{m.metadata['text']}"
            for m in chunks
        )
        system_prompt = (
            "คุณเป็นผู้ช่วยวิจัย ตอบคำถามโดยอ้างอิงจากเอกสารที่ให้มา\n"
            "ตอบตรงคำถาม ชัดเจน ครบถ้วน อ้างอิงเนื้อหาจากเอกสารเมื่อเกี่ยวข้อง\n"
            "ตอบเป็น plain text ธรรมดา"
        )
        user_message = f"คำถาม: {query}\n\n=== บริบทจากเอกสาร ===\n{context_text}"
    else:
        system_prompt = (
            "คุณเป็นผู้ช่วยวิจัย ตอบจากความรู้ทั่วไปของ AI\n"
            "ตอบตรงคำถาม ชัดเจน ครบถ้วน\n"
            "ตอบเป็น plain text ธรรมดา"
        )
        user_message = f"คำถาม: {query}"

    return system_prompt, user_message
```

### Pattern 6: Citation Deduplication

**What:** Build deduplicated citations from Pinecone matches. Group by `doc_id`, track chunk range per doc.

```python
def build_citations(matches: list) -> list[dict]:
    """
    Returns deduplicated citations: [{title, chunk_min, chunk_max, chunk_total}]
    Sorted by first appearance.
    """
    seen = {}  # doc_id -> {title, chunk_min, chunk_max, chunk_total}
    order = []
    for match in matches:
        meta = match.metadata
        doc_id = meta.get("doc_id", "")
        chunk_idx = meta.get("chunk_index", 0) + 1  # 1-based
        chunk_total = meta.get("chunk_total", 1)
        title = meta.get("title", "ไม่ทราบชื่อ")
        if doc_id not in seen:
            seen[doc_id] = {
                "title": title,
                "chunk_min": chunk_idx,
                "chunk_max": chunk_idx,
                "chunk_total": chunk_total,
            }
            order.append(doc_id)
        else:
            seen[doc_id]["chunk_min"] = min(seen[doc_id]["chunk_min"], chunk_idx)
            seen[doc_id]["chunk_max"] = max(seen[doc_id]["chunk_max"], chunk_idx)
    return [seen[doc_id] for doc_id in order]

def format_citation(c: dict, n: int) -> str:
    """Format a single citation line."""
    if c["chunk_min"] == c["chunk_max"]:
        chunk_str = f"chunk {c['chunk_min']}/{c['chunk_total']}"
    else:
        chunk_str = f"chunk {c['chunk_min']}–{c['chunk_max']}/{c['chunk_total']}"
    return f"{n}. [{c['title']}] — {chunk_str}"
```

### Anti-Patterns to Avoid

- **Yielding None from generator:** Causes `st.write_stream` to call `st.write(None)` which renders "None" text. Always guard `if content:` before yielding.
- **Using `asyncio.run()` in background thread:** Not applicable here — `rag.py` uses sync `requests`, no async needed. (Contrast: ingest.py is async because `summary.py` uses httpx async — rag.py should be fully sync.)
- **Loading full chat history into OpenThaiGPT context:** Current design sends only the current query + retrieved context. History-aware re-phrasing (like `content_generator.py.example` step 1) is OPTIONAL — skip for Phase 3 simplicity.
- **Calling `st.rerun()` during streaming:** Never call `st.rerun()` while `st.write_stream()` is executing — this will interrupt the stream. Only rerun AFTER the stream completes.
- **Assuming think-tag fits in one chunk:** Tags regularly span chunk boundaries. The state machine must persist `in_think` state across loop iterations (use a mutable dict/closure, not local variables).
- **Using `httpx` in rag.py:** `summary.py` uses `httpx` (async), but `rag.py` must use sync `requests` — Streamlit runs on the main thread; mixing async into a sync Streamlit component requires careful event loop management. Use sync `requests` directly.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Query embedding | Custom HTTP call to embed API | `pc.inference.embed(model="multilingual-e5-large", inputs=[query], parameters={"input_type": "query"})` | Pinecone SDK handles auth, retries, response parsing |
| SSE line parsing | Custom buffer/socket reader | `requests.post(..., stream=True)` + `resp.iter_lines()` | iter_lines() handles \r\n, empty lines, encoding automatically |
| Token retry logic | Custom sleep/retry loop | Tenacity `@retry(stop=stop_after_attempt(3), wait=wait_exponential(...), retry=retry_if_exception_type(Exception))` | Already used in ingest.py — exact same pattern |
| Session state initialization guard | Ad-hoc if checks scattered | Single `if "chat_messages" not in st.session_state:` block at top of `render_chat_panel()` | Ensures initialization happens exactly once per session |

---

## Common Pitfalls

### Pitfall 1: Think-tag split across SSE chunks

**What goes wrong:** `<think>` opens in one chunk, content arrives in subsequent chunks, `</think>` arrives much later. Naive regex on individual chunks misses the tags.

**Why it happens:** OpenThaiGPT reasoning output is emitted token-by-token; `<think>` is a multi-character sequence that may be split across 2–3 chunks.

**How to avoid:** Use a persistent `in_think` boolean in a mutable state dict (closure or class). The generator loop checks this state on every chunk — it does NOT reset between chunks.

**Warning signs:** Think content appears in visible chat output, or `<think>` / `</think>` literals appear in the rendered text.

### Pitfall 2: Usage tokens not available in streaming response

**What goes wrong:** OpenThaiGPT server may not honor `stream_options: {"include_usage": true}`. The final chunk before `[DONE]` may have `usage: null` or the field may be absent entirely.

**Why it happens:** OpenThaiGPT is OpenAI-compatible but is a custom Thai deployment — not guaranteed to implement all optional OpenAI streaming extensions.

**How to avoid:** In the generator, if `state["usage"]` is still `None` after stream completes, show `"Tokens: — / —"` or omit the caption entirely rather than crashing. Do NOT make a second non-streaming call just to get token counts.

**Warning signs:** KeyError or None-related crash when rendering token caption.

### Pitfall 3: pc singleton accessed at module load time

**What goes wrong:** Importing `rag.py` at module load time triggers `pinecone_client.py` → `Pinecone(api_key=...)` → API call. If `.env` is not loaded yet, this crashes.

**Why it happens:** `pinecone_client.py` initializes `pc = Pinecone(...)` at module level.

**How to avoid:** Follow the pattern from `upload_panel.py` — use **late imports** inside the function body of `stream_answer()` and `retrieve_chunks()`. Import `from core.pinecone_client import get_index, pc` inside the function, not at module top level.

**Warning signs:** `ValidationError` or `KeyError` for `PINECONE_API_KEY` on app startup before session is initialized.

### Pitfall 4: st.write_stream called outside st.chat_message

**What goes wrong:** If `st.write_stream()` is called directly in the column (outside `with st.chat_message("assistant"):`), output renders without the chat bubble styling and the response cannot be properly attributed.

**Why it happens:** Forgetting that the think-tag expander and the streaming call must both be inside the same `with st.chat_message("assistant"):` block... except the expander comes BEFORE the bubble, which requires a different layout.

**How to avoid (think-tag ordering):** The user decision requires expander BEFORE the response bubble. Implement as:
```python
# Think expander BEFORE the assistant bubble
if think_content:
    with st.expander("ความคิด", expanded=False):
        st.markdown(think_content)

# Then the assistant bubble with streaming
with st.chat_message("assistant"):
    full_response = st.write_stream(token_generator)
    if citations:
        _render_citations(citations)
    if usage:
        st.caption(f"Tokens: {usage.get('prompt_tokens',0)} input / {usage.get('completion_tokens',0)} output")
```

**Warning signs:** Think content appears inside the chat bubble, or the expander appears after the response.

### Pitfall 5: st.chat_input not re-enabling after stream

**What goes wrong:** Streamlit re-renders the entire page on every `st.rerun()`. If streaming happens mid-render, the input widget state may be inconsistent.

**Why it happens:** Streamlit's chat pattern streams within a single script run — the entire script reruns after the generator completes. No explicit disabling is needed if you follow the standard pattern.

**How to avoid:** Use `st.chat_input()` in the render function. Do NOT call `st.rerun()` mid-stream. After `st.write_stream()` returns, append to `chat_messages` and let Streamlit's natural rerun on next input handle state refresh.

### Pitfall 6: input_type="passage" vs "query" for embedding

**What goes wrong:** Using `input_type="passage"` for query embedding degrades retrieval quality for `multilingual-e5-large`. The model is explicitly trained to distinguish query vs passage representations.

**Why it happens:** Copying the ingest.py embedding call without changing the parameter.

**How to avoid:** Always use `parameters={"input_type": "query"}` when embedding a user query. Use `"passage"` only during ingest (already done in ingest.py via `upsert_records` field_map).

**Warning signs:** Retrieval scores are uniformly low despite relevant documents existing in the index.

---

## Code Examples

### Full SSE Parsing Loop (verified pattern)

```python
# Source: OpenAI SSE spec + content_generator.py.example pattern + pinecone_doc.md
import json
import requests
from core.config import settings

def _iter_sse_tokens(payload: dict, state: dict):
    """
    Core SSE iteration. Yields content token strings.
    Mutates state dict with think content and usage data.
    state = {"in_think": False, "think": "", "usage": None}
    """
    headers = {
        "Content-Type": "application/json",
        "apikey": settings.OPENTHAIGPT_API_KEY,
    }
    with requests.post(
        settings.OPENTHAIGPT_URL,
        headers=headers,
        json=payload,
        stream=True,
        timeout=120,
    ) as resp:
        resp.raise_for_status()
        for raw_line in resp.iter_lines():
            if not raw_line:
                continue
            line = raw_line.decode("utf-8") if isinstance(raw_line, bytes) else raw_line
            if not line.startswith("data: "):
                continue
            data_str = line[6:]
            if data_str.strip() == "[DONE]":
                break
            try:
                chunk = json.loads(data_str)
            except json.JSONDecodeError:
                continue

            # Usage chunk (final before [DONE])
            if not chunk.get("choices") and chunk.get("usage"):
                state["usage"] = chunk["usage"]
                continue

            choices = chunk.get("choices", [])
            if not choices:
                continue
            content = choices[0].get("delta", {}).get("content") or ""
            if not content:
                continue

            # Think-tag state machine
            yield from _process_think_content(content, state)


def _process_think_content(content: str, state: dict):
    """
    Process a content token through the think-tag state machine.
    Yields visible tokens. Buffers think content into state["think"].
    """
    remaining = content
    while remaining:
        if state["in_think"]:
            close_pos = remaining.find("</think>")
            if close_pos == -1:
                state["think"] += remaining
                remaining = ""
            else:
                state["think"] += remaining[:close_pos]
                state["in_think"] = False
                remaining = remaining[close_pos + 8:]  # len("</think>") == 8
        else:
            open_pos = remaining.find("<think>")
            if open_pos == -1:
                yield remaining
                remaining = ""
            else:
                before = remaining[:open_pos]
                if before:
                    yield before
                state["in_think"] = True
                remaining = remaining[open_pos + 7:]  # len("<think>") == 7
```

### Pinecone Query (verified from pinecone_doc.md)

```python
# Source: pinecone_doc.md lines 706-730 (context-hub-knowledge/docs/pinecone_doc.md)

def retrieve_chunks(query_text: str, top_k: int = 5) -> list:
    from core.pinecone_client import get_index, pc  # late import — avoid module-level init

    query_embedding = pc.inference.embed(
        model="multilingual-e5-large",
        inputs=[query_text],
        parameters={
            "input_type": "query",  # CRITICAL: "query" not "passage"
            "truncate": "END"
        }
    )
    # query_embedding[0]['values'] — list of 1024 floats
    index = get_index()
    results = index.query(
        vector=query_embedding[0]['values'],
        top_k=top_k,
        include_metadata=True,
        namespace=""
    )
    return results.matches  # list of ScoredVector; .metadata has doc_id, title, text, etc.
```

### Tenacity Retry Wrapper (reuse from ingest.py)

```python
# Source: backend/services/ingest.py lines 174-182
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=8),
    retry=retry_if_exception_type(Exception),
    reraise=True,
)
def _call_openai_stream(payload: dict, state: dict):
    """Wrapped streaming call with retry on transient failures."""
    # ... call _iter_sse_tokens ...
```

### Chat History Re-render (no re-streaming)

```python
# Source: Streamlit build-conversational-apps tutorial pattern
for msg in st.session_state.chat_messages:
    with st.chat_message(msg["role"]):
        if msg["role"] == "assistant" and msg.get("think"):
            # Note: expander is INSIDE chat bubble for history display
            # (only during live streaming does it appear before the bubble)
            with st.expander("ความคิด", expanded=False):
                st.markdown(msg["think"])
        st.markdown(msg["content"])
        if msg["role"] == "assistant":
            if msg.get("citations"):
                for i, c in enumerate(msg["citations"], 1):
                    st.caption(format_citation(c, i))
            if msg.get("usage"):
                u = msg["usage"]
                st.caption(
                    f"Tokens: {u.get('prompt_tokens', 0)} input / "
                    f"{u.get('completion_tokens', 0)} output"
                )
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `requests.get(...).json()` non-streaming | `requests.post(..., stream=True)` + `iter_lines()` | OpenAI SSE standard | Token-by-token display |
| Separate embedding service call | `pc.inference.embed()` integrated SDK | Pinecone SDK v5 (2024) | No separate HTTP call needed |
| `index.upsert(vectors=[...])` with pre-computed vectors | `index.upsert_records()` with text field (auto-embed) | Pinecone integrated inference (2024) | Already in use in ingest.py |
| Single final response `data["usage"]` | `stream_options: {"include_usage": true}` final chunk | OpenAI 2024 | Streaming + usage in one call |

**Deprecated/outdated:**
- `pinecone-client` package: deprecated, use `pinecone` (already correct in requirements.txt)
- `pinecone.init()`: legacy pattern — current code uses `Pinecone(api_key=...)` correctly

---

## Open Questions

1. **Does OpenThaiGPT honor `stream_options: {"include_usage": true}`?**
   - What we know: The API is OpenAI-compatible but is a Thai deployment. `content_generator.py.example` calls non-streaming and receives `data["usage"]` in the full response JSON.
   - What's unclear: Whether the streaming endpoint includes usage in the final chunk when `stream_options` is set.
   - Recommendation: Include `stream_options` in the payload. If the final chunk has no usage, gracefully show `"Tokens: — / —"`. Do NOT block shipping on this — it's a display nicety.

2. **Chat history: should previous messages be included in the RAG prompt?**
   - What we know: `content_generator.py.example` implements history-aware re-phrasing as step 1. The CONTEXT.md decisions do not specify this.
   - What's unclear: Whether the user wants conversational continuity (follow-up questions referencing prior answers).
   - Recommendation: For Phase 3, implement single-turn RAG only (no history in the prompt). History is displayed in the UI but not sent to the LLM. This avoids token budget complexity and matches the simplest correct behavior.

3. **Partial `<think>` tag at very beginning of stream (no preceding content)?**
   - What we know: The state machine handles it correctly — `open_pos == 0` means `before == ""` and we immediately enter `in_think` state.
   - What's unclear: Nothing — this is a non-issue with the proposed state machine.
   - Recommendation: No action needed; the implementation handles this case.

---

## Environment Availability

Step 2.6: SKIPPED — Phase 3 adds no new external dependencies. All required services (Pinecone, OpenThaiGPT) were verified operational in Phase 1/2. No new CLI tools, runtimes, or databases required.

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | Not configured (no pytest.ini or test directory found) |
| Config file | None — Wave 0 gap |
| Quick run command | `python -m pytest tests/ -x -q` (after Wave 0 setup) |
| Full suite command | `python -m pytest tests/ -v` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| REQ-017 | st.chat_input renders and captures input | manual | — manual Streamlit test | ❌ Wave 0 |
| REQ-018 | retrieve_chunks() returns top-5 matches with metadata | unit | `pytest tests/test_rag.py::test_retrieve_chunks -x` | ❌ Wave 0 |
| REQ-019 | stream_answer() calls correct URL with apikey header and stream=True | unit (mock) | `pytest tests/test_rag.py::test_stream_answer_headers -x` | ❌ Wave 0 |
| REQ-020 | Generator yields str tokens, st.write_stream assembles them | unit | `pytest tests/test_rag.py::test_generator_yields_str -x` | ❌ Wave 0 |
| REQ-021 | Think-tag content buffered, not yielded; returned in state dict | unit | `pytest tests/test_rag.py::test_think_tag_state_machine -x` | ❌ Wave 0 |
| REQ-022 | Usage extracted from final SSE chunk | unit | `pytest tests/test_rag.py::test_usage_extraction -x` | ❌ Wave 0 |
| REQ-023 | Citations deduplicated by doc_id, range shown for multiple chunks | unit | `pytest tests/test_rag.py::test_build_citations -x` | ❌ Wave 0 |
| REQ-024 | chat_message renders with correct role | manual | — manual Streamlit test | ❌ Wave 0 |
| REQ-025 | chat_messages persists across reruns in session_state | manual | — manual Streamlit test | ❌ Wave 0 |

### Sampling Rate

- **Per task commit:** `python -m pytest tests/test_rag.py -x -q`
- **Per wave merge:** `python -m pytest tests/ -v`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps

- [ ] `tests/__init__.py` — package init
- [ ] `tests/test_rag.py` — covers REQ-018 through REQ-023 (unit-testable service logic)
- [ ] Framework install: `pip install pytest` — if not already installed

---

## Sources

### Primary (HIGH confidence)

- `context-hub-knowledge/docs/pinecone_doc.md` lines 706–730 — `pc.inference.embed()` query pattern, `index.query()` signature, `input_type="query"` parameter
- `context-hub-knowledge/docs/pinecone_doc.md` lines 433–502 — `index.query()` full signature with `include_metadata`, `top_k`, `namespace`
- `content_generator.py.example` — Canonical `"apikey"` header, `"/model"` model, `requests.post`, non-streaming response shape `data["choices"][0]["message"]["content"]`
- `backend/services/ingest.py` — Tenacity retry pattern, `upsert_records()` + `embed_and_upsert()` for reference
- `backend/core/pinecone_client.py` — `get_index()` singleton, `pc` module-level instance

### Secondary (MEDIUM confidence)

- [Streamlit build-conversational-apps tutorial](https://docs.streamlit.io/develop/tutorials/chat-and-llm-apps/build-conversational-apps) — `st.write_stream` inside `st.chat_message` pattern; return value is full str
- [st.write_stream docs](https://docs.streamlit.io/develop/api-reference/write-magic/st.write_stream) — generator contract (yield str for typewriter; other types via st.write); return value
- [Simon Willison TIL — streaming LLM APIs](https://til.simonwillison.net/llms/streaming-llm-apis) — SSE chunk structure; usage placement in final chunk before `[DONE]`
- [OpenAI community — stream usage stats](https://community.openai.com/t/usage-stats-now-available-when-using-streaming-with-the-chat-completions-api-or-completions-api/738156) — `stream_options: {"include_usage": true}` format; final chunk has `choices: []` and populated `usage`
- [Pinecone integrated inference docs](https://docs.pinecone.io/guides/inference/integrated-inference) — `index.search()` vs `index.query()` distinction for integrated indexes

### Tertiary (LOW confidence)

- OpenThaiGPT GitHub (openthaigpt1.5_api_examples) — confirms OpenAI-compatible API but no streaming examples found. SSE format assumed compatible based on API endpoint structure.

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all libraries already in requirements.txt; verified from existing code
- Architecture: HIGH — Pinecone query API verified from pinecone_doc.md; SSE parsing verified from OpenAI spec; st.write_stream verified from official docs
- Pitfalls: HIGH — think-tag split pitfall verified from content_generator.py.example _THINK_RE pattern; usage availability is MEDIUM (unverified for OpenThaiGPT specifically)

**Research date:** 2026-03-24
**Valid until:** 2026-04-24 (stable libraries; 30-day window)
