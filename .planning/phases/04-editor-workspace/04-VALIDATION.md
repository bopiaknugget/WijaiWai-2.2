---
phase: 4
slug: editor-workspace
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-24
---

# Phase 4 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.0+ + Streamlit AppTest |
| **Config file** | none — pytest uses default discovery |
| **Quick run command** | `pytest tests/test_editor_panel.py -v` |
| **Full suite command** | `pytest tests/ -v` |
| **Estimated runtime** | ~15 seconds |

---

## Sampling Rate

- **After every task commit:** Run `pytest tests/test_editor_panel.py -v`
- **After every plan wave:** Run `pytest tests/ -v`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** ~15 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 4-01-01 | 04-01 | 0 | REQ-026–031 | unit stub | `pytest tests/test_editor_panel.py -x` | ❌ W0 | ⬜ pending |
| 4-01-02 | 04-01 | 1 | REQ-026 | unit (AppTest) | `pytest tests/test_editor_panel.py::TestEditorInit -x` | ❌ W0 | ⬜ pending |
| 4-01-03 | 04-01 | 1 | REQ-027 | smoke (AppTest) | `pytest tests/test_editor_panel.py::TestEditorFont -x` | ❌ W0 | ⬜ pending |
| 4-01-04 | 04-01 | 1 | REQ-028 | unit (AppTest) | `pytest tests/test_editor_panel.py::TestEditorButtons -x` | ❌ W0 | ⬜ pending |
| 4-01-05 | 04-01 | 1 | REQ-029 | unit (AppTest) | `pytest tests/test_editor_panel.py::TestEditorAIAction -x` | ❌ W0 | ⬜ pending |
| 4-01-06 | 04-01 | 1 | REQ-030 | unit (AppTest) | `pytest tests/test_editor_panel.py::TestCustomInstruction -x` | ❌ W0 | ⬜ pending |
| 4-01-07 | 04-01 | 1 | REQ-031 | unit (AppTest mock) | `pytest tests/test_editor_panel.py::TestEditorRAG -x` | ❌ W0 | ⬜ pending |
| 4-02-01 | 04-02 | 2 | REQ-030 | unit (AppTest) | `pytest tests/test_editor_panel.py::TestCustomInstruction -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_editor_panel.py` — stubs for REQ-026 through REQ-031 (new file)
- [ ] `tests/conftest.py` — verify `make_stream_answer` mock patch exists (already present from Phase 3 — reuse without modification)

*Existing AppTest helpers and all_mocks context manager in conftest.py are sufficient. No new conftest changes needed.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Right-click bubble appears on text selection | REQ-028 (inline edit mode) | AppTest does not execute JavaScript; JS component not testable headlessly | 1. Run `streamlit run app.py`; 2. Type text in editor; 3. Highlight text; 4. Right-click; 5. Verify Thai bubble prompt appears; 6. Type instruction; 7. Verify AI replaces selection |
| Right-click on empty space shows append bubble | REQ-028 (append mode) | Same as above — JavaScript interaction | 1. Leave editor empty or click in blank area; 2. Right-click; 3. Verify "ต้องการเพิ่ม content อะไร?" prompt; 4. Submit; 5. Verify content appended |
| Sarabun font visually renders in editor | REQ-027 | Font rendering is visual/browser-dependent | Open app in browser; inspect textarea; confirm computed font-family is Sarabun |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 15s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
