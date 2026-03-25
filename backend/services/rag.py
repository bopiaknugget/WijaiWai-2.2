"""
RAG query service — embed query via Pinecone Inference API, retrieve top-5 chunks,
assemble augmented Thai system prompt, stream OpenThaiGPT tokens with think-tag
buffering, citation extraction, and token usage capture.

Public API:
    stream_answer(query: str, doc_list: list) -> tuple[generator, state_dict, citations_list]
"""

import json
import requests
import requests.exceptions

# Think-tag constants (used in state machine)
_THINK_OPEN = "<think>"
_THINK_CLOSE = "</think>"

# Warning prefix when no documents are in the knowledge base
_NO_DOC_WARNING = "⚠️ หมายเหตุ: ไม่พบเอกสารในฐานข้อมูล — ตอบจากความรู้ทั่วไปของ AI\n\n"


def stream_answer(query: str, doc_list: list) -> tuple:
    """
    RAG query: embed -> retrieve -> augment prompt -> stream OpenThaiGPT.

    Args:
        query: User's question text
        doc_list: Current st.session_state.doc_list (list of doc dicts).
                  If empty, skip retrieval and warn user.

    Returns:
        tuple of (generator, state, citations)
        - generator: yields str tokens for st.write_stream()
        - state: mutable dict {"think": "", "in_think": False, "usage": None}
                 populated as side-effect during generation
        - citations: list of formatted citation strings (built before streaming)
    """
    # Late imports to avoid Pinecone SDK initialization at module load time
    from core.pinecone_client import get_index, pc
    from core.config import settings

    # ── Step 1: Retrieval ─────────────────────────────────────────────────────
    matches = []
    citations = []

    if doc_list:
        query_embedding = pc.inference.embed(
            model="multilingual-e5-large",
            inputs=[query],
            parameters={"input_type": "query", "truncate": "END"}
        )
        index = get_index()
        results = index.query(
            vector=query_embedding[0]["values"],
            top_k=5,
            include_metadata=True,
            namespace="default"
        )
        matches = results.matches

    # ── Step 2: Citation extraction ───────────────────────────────────────────
    # Deduplicate by doc_id, aggregate chunk ranges
    seen = {}  # doc_id -> {"title": str, "chunks": [int], "chunk_total": int}
    for m in matches:
        # Support both attribute-access and dict-style metadata
        md = m.metadata if hasattr(m, "metadata") else m.get("metadata", {})
        doc_id = md.get("doc_id", "")
        if doc_id not in seen:
            seen[doc_id] = {
                "title": md.get("title", "ไม่ทราบชื่อ"),
                "chunks": [],
                "chunk_total": md.get("chunk_total", 0),
            }
        seen[doc_id]["chunks"].append(md.get("chunk_index", 0))

    for i, (doc_id, info) in enumerate(seen.items(), 1):
        chunks_sorted = sorted(info["chunks"])
        total = info["chunk_total"]
        if len(chunks_sorted) == 1:
            chunk_str = f"chunk {chunks_sorted[0]}/{total}"
        else:
            chunk_str = f"chunk {chunks_sorted[0]}–{chunks_sorted[-1]}/{total}"
        citations.append(f"{i}. [{info['title']}] — {chunk_str}")

    # ── Step 3: Prompt assembly ───────────────────────────────────────────────
    if matches:
        context_text = "\n\n".join(
            (m.metadata if hasattr(m, "metadata") else m.get("metadata", {})).get("text", "")
            for m in matches
        )
        system_prompt = (
            "คุณเป็นผู้ช่วยวิจัยที่ตอบคำถามจากเอกสาร ตอบเป็นภาษาไทย "
            "อ้างอิงเนื้อหาจากบริบทที่ให้มา หากบริบทไม่เพียงพอให้บอกตรงๆ\n\n"
            f"=== บริบทจากเอกสาร ===\n{context_text}"
        )
    else:
        system_prompt = (
            "คุณเป็นผู้ช่วยวิจัย ตอบเป็นภาษาไทย "
            "ไม่มีเอกสารในฐานข้อมูล — ตอบจากความรู้ทั่วไปของคุณ"
        )

    # ── Step 4 & 5: Build state dict and SSE streaming generator ─────────────
    state = {"think": "", "in_think": False, "usage": None}
    no_doc = not doc_list

    def _generator():
        # Step 4: Yield no-document warning prefix first if applicable
        if no_doc:
            yield _NO_DOC_WARNING

        # Step 5: POST to OpenThaiGPT with stream=True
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
            "stream_options": {"include_usage": True},
        }

        try:
            resp = requests.post(
                settings.OPENTHAIGPT_URL,
                headers=headers,
                json=payload,
                stream=True,
                timeout=120,
            )
            resp.raise_for_status()
        except requests.exceptions.HTTPError as exc:
            status_code = exc.response.status_code if exc.response is not None else 0
            if status_code == 429:
                yield "[ข้อผิดพลาด: API rate limit — กรุณารอสักครู่]"
            else:
                yield "[ข้อผิดพลาด: ไม่สามารถเชื่อมต่อ AI ได้]"
            return
        except Exception:
            yield "[ข้อผิดพลาด: ไม่สามารถเชื่อมต่อ AI ได้]"
            return

        # Parse SSE lines
        for raw_line in resp.iter_lines():
            if not raw_line:
                continue
            line = raw_line.decode("utf-8") if isinstance(raw_line, bytes) else raw_line
            if not line.startswith("data: "):
                continue
            data_str = line[6:]  # Strip "data: " prefix (first 6 chars)
            if data_str == "[DONE]":
                break
            try:
                chunk = json.loads(data_str)
            except json.JSONDecodeError:
                continue

            # Capture token usage from final chunk (choices == [], usage != null)
            if not chunk.get("choices") and chunk.get("usage"):
                state["usage"] = chunk["usage"]
                continue

            # Extract content token from delta
            choices = chunk.get("choices", [])
            if not choices:
                continue
            content = choices[0].get("delta", {}).get("content") or ""
            if not content:
                continue

            # Think-tag state machine — buffer think content, yield visible content
            remaining = content
            while remaining:
                if state["in_think"]:
                    close_pos = remaining.find(_THINK_CLOSE)
                    if close_pos == -1:
                        state["think"] += remaining
                        remaining = ""
                    else:
                        state["think"] += remaining[:close_pos]
                        state["in_think"] = False
                        remaining = remaining[close_pos + len(_THINK_CLOSE):]
                else:
                    open_pos = remaining.find(_THINK_OPEN)
                    if open_pos == -1:
                        yield remaining
                        remaining = ""
                    else:
                        before = remaining[:open_pos]
                        if before:
                            yield before
                        state["in_think"] = True
                        remaining = remaining[open_pos + len(_THINK_OPEN):]

    return _generator(), state, citations
