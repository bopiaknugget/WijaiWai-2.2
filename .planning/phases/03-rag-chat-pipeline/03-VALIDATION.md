---
phase: 3
slug: rag-chat-pipeline
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-24
---

# Phase 3 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | Manual (Streamlit UI) + Python import checks |
| **Config file** | none — no automated test suite for Streamlit UI |
| **Quick run command** | `python -c "from backend.services import rag; print('rag.py imports OK')"` |
| **Full suite command** | `streamlit run app.py --server.headless true &` (manual UI verification) |
| **Estimated runtime** | ~5 seconds (import check) / manual for UI |

---

## Sampling Rate

- **After every task commit:** Run import check (`python -c "from backend.services import rag"`)
- **After every plan wave:** Manual Streamlit smoke test
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 10 seconds (import check)

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 3-01-01 | 01 | 1 | REQ-018 | import | `python -c "from backend.services.rag import stream_answer; print('OK')"` | ❌ W0 | ⬜ pending |
| 3-01-02 | 01 | 1 | REQ-019 | import | `python -c "from backend.services.rag import stream_answer; print('OK')"` | ❌ W0 | ⬜ pending |
| 3-01-03 | 01 | 1 | REQ-020,021 | import | `python -c "from backend.services.rag import stream_answer; print('OK')"` | ❌ W0 | ⬜ pending |
| 3-02-01 | 02 | 1 | REQ-017,024,025 | import | `python -c "from components.chat_panel import render_chat_panel; print('OK')"` | ❌ W0 | ⬜ pending |
| 3-02-02 | 02 | 2 | REQ-021,022,023 | manual | Manual: upload doc → ask question → verify expander/citations/tokens | ❌ W0 | ⬜ pending |
| 3-02-03 | 02 | 2 | REQ-020 | manual | Manual: observe token-by-token streaming in chat panel | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `backend/services/rag.py` — created with `stream_answer()` function stub
- [ ] `components/chat_panel.py` — created with `render_chat_panel()` function stub

*Wave 0 creates the files; subsequent tasks fill them with implementation.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Token-by-token streaming visible in UI | REQ-020 | st.write_stream() rendering requires live browser | Launch app, ask question, observe character-by-character output |
| Think-tag expander appears BEFORE response bubble | REQ-021 | Layout ordering requires visual inspection | Ask question that triggers think-tags; verify expander above chat bubble |
| Citation list shows correct doc titles + chunk range | REQ-023 | Requires real Pinecone data | Upload a PDF, ask related question, check citations below response |
| No-doc warning in Thai when knowledge base empty | REQ-018 | Requires empty Pinecone state | Delete all docs, ask question, verify warning prefix appears |
| Chat history persists across reruns within session | REQ-025 | Requires Streamlit session | Trigger rerun (upload file), verify chat messages still visible |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 10s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
