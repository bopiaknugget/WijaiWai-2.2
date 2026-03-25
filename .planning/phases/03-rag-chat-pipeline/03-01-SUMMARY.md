---
phase: 03-rag-chat-pipeline
plan: "01"
subsystem: rag-service
tags: [rag, streaming, pinecone, openthaigpt, think-tags, citations]
dependency_graph:
  requires:
    - core.pinecone_client (get_index, pc)
    - core.config (settings.OPENTHAIGPT_API_KEY, settings.OPENTHAIGPT_URL)
  provides:
    - backend/services/rag.py → stream_answer()
  affects:
    - components/chat_panel.py (Plan 03-02 consumes stream_answer)
tech_stack:
  added: []
  patterns:
    - Late imports inside stream_answer() to avoid Pinecone SDK init at module load
    - SSE parsing via requests.iter_lines() with data: prefix stripping
    - Think-tag state machine with in_think flag and think buffer in mutable state dict
    - Citation deduplication by doc_id with chunk range aggregation
key_files:
  created:
    - backend/services/rag.py
  modified: []
decisions:
  - "Late imports inside stream_answer() — consistent with upload_panel.py pattern; prevents Pinecone SDK init at module load time"
  - "State dict returned as mutable reference — chat_panel can read think/usage after generator exhausts without separate callback"
  - "Citations built before streaming begins — avoids race condition where UI shows citations before first token"
  - "No-doc warning yielded as first generator token — chat panel renders it inline with the response stream"
  - "requests.post(stream=True) not httpx — matches CLAUDE.md constraint; sync requests only"
metrics:
  duration_seconds: 125
  completed_date: "2026-03-24"
  tasks_completed: 1
  tasks_total: 1
  files_created: 1
  files_modified: 0
---

# Phase 3 Plan 01: RAG Query Service Summary

**One-liner:** RAG streaming service using Pinecone multilingual-e5-large embeddings, top-5 retrieval, and OpenThaiGPT SSE streaming with think-tag state machine and citation deduplication.

---

## What Was Built

`backend/services/rag.py` — single-file RAG service (200 lines) with one public function:

```python
def stream_answer(query: str, doc_list: list) -> tuple[generator, state_dict, citations_list]
```

The function:
1. Embeds the query via `pc.inference.embed()` (Pinecone multilingual-e5-large)
2. Retrieves top-5 matching chunks via `index.query()` with metadata
3. Assembles a Thai-language system prompt with retrieved context (or no-context fallback)
4. Returns a generator that streams OpenThaiGPT tokens via `requests.post(stream=True)` + `iter_lines()`
5. Buffers `<think>...</think>` content into `state["think"]`, never yielding it to the UI
6. Captures token usage from the final SSE chunk into `state["usage"]`
7. Builds deduplicated citations from Pinecone match metadata (keyed by doc_id, chunk ranges aggregated)
8. Yields a Thai warning prefix as the first token when `doc_list` is empty

---

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Create rag.py with stream_answer() | b08eb5e | backend/services/rag.py |

---

## Deviations from Plan

None — plan executed exactly as written.

---

## Verification Results

- Import check: `from services.rag import stream_answer` — PASSED
- Forbidden patterns (`import openai`, `from openai`, `Bearer`): NOT present — PASSED
- Required patterns: all 19 patterns verified present — PASSED
- File line count: 200 lines (minimum 100) — PASSED

---

## Known Stubs

None — stream_answer() is fully wired. It requires live Pinecone and OpenThaiGPT credentials to execute end-to-end, but the service implementation is complete. The chat_panel.py consumer (Plan 03-02) will call this function.

---

## Self-Check: PASSED

- backend/services/rag.py: FOUND
- Commit b08eb5e: FOUND (git log confirmed)
