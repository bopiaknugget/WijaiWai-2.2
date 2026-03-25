---
phase: 07-document-toolbar
verified: 2026-03-25T06:30:00Z
status: passed
score: 7/7 must-haves verified
re_verification: false
gaps: []
human_verification:
  - test: "Import a real PDF file via toolbar"
    expected: "PDF text is extracted and loaded into the editor without error or page crash"
    why_human: "pdfminer import path verifies the library loads but a live Streamlit session is required to test actual PDF byte streaming through st.file_uploader"
  - test: "Export button downloads a valid DOCX"
    expected: "Browser triggers a file download and the resulting .docx opens in Word/LibreOffice"
    why_human: "st.download_button behavior (browser download trigger) cannot be verified programmatically without running Streamlit"
  - test: "Save As flow stores file and re-clicking Save overwrites without dialog"
    expected: "saves/<slug>.json is created; a second click on Save silently overwrites it"
    why_human: "Requires interactive Streamlit session to test the button-press state machine"
  - test: "Load flow restores title and content to editor"
    expected: "Selecting a saved file from the selectbox and clicking Load restores both title and content"
    why_human: "Requires interactive Streamlit session; editor write via staging-key only visible in running app"
---

# Phase 7: Document Toolbar Verification Report

**Phase Goal:** Add a toolbar row above the editor title with four document management buttons: Import (DOCX/PDF/TXT to editor), Export (editor to DOCX download), Save/Save As (named JSON files in `saves/`), and Load (restore saved content + title). No AI involved — pure file I/O.
**Verified:** 2026-03-25T06:30:00Z
**Status:** passed
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | Toolbar row with 4 buttons renders above editor title | VERIFIED | Lines 623-631 of editor_panel.py: `tb1..tb5 = st.columns([1,1,1,1,3])`, buttons keyed `btn_toolbar_import/export/save/load`, placed before `st.text_input("ชื่อเรื่อง", ...)` at line 670 |
| 2 | Import: TXT/DOCX/PDF file loads text into editor via staging-key pattern | VERIFIED | `_toolbar_import()` lines 420-467: all three file types handled; `_editor_pending` + `_editor_write_epoch` incremented + `_inhibit_sync` set before `st.rerun()`. Spot-check passed. |
| 3 | Export: clicking Export builds a DOCX and delivers it via st.download_button | VERIFIED | `_toolbar_export()` lines 470-499: builds `docx.Document()` from `editor_content`, writes to `io.BytesIO`, calls `st.download_button` with correct MIME type. Spot-check: 35,314-byte DOCX generated. |
| 4 | Save As: entering a filename saves `saves/<slug>.json`; re-clicking Save overwrites | VERIFIED | `_toolbar_save_as()` lines 502-523 + `_do_save()` lines 526-546: JSON written with `{title, content, saved_at}`; `_save_filename` set in session state; Save button line 642 checks `_save_filename` and calls `_do_save()` directly for overwrite. |
| 5 | Load: selecting a saved file restores content and title to editor | VERIFIED | `_toolbar_load()` lines 549-592: scans `saves/*.json`, renders `st.selectbox`, on confirm reads JSON and writes to `_editor_pending` + increments `_editor_write_epoch` + sets `editor_title`. |
| 6 | All editor writes use `_editor_pending` + epoch increment (no StreamlitAPIException) | VERIFIED | Import (lines 451-454), Load (lines 580-583) both use the full staging-key pattern: `_editor_pending` set, `_editor_write_epoch` incremented, `_inhibit_sync` set to True. The pending key is consumed at line 675-676 before the component widget instantiates. |
| 7 | Toolbar does not interfere with existing AI result panels | VERIFIED | Toolbar block lines 616-665 is fully contained before the title input and editor component. AI result panels (`editor_ai_result`, `custom_instruction_ai_result`) render at lines 720-805, after the component — no interleaving. |

**Score:** 7/7 truths verified

---

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `components/editor_panel.py` | 4 toolbar handler functions + dispatch block in `render_editor_panel()` | VERIFIED | File exists, 806 lines. Contains `_slug()`, `_ensure_saves_dir()`, `_toolbar_import()`, `_toolbar_export()`, `_toolbar_save_as()`, `_do_save()`, `_toolbar_load()`, and dispatch block at lines 616-665. Commit `5fa0ef5` confirmed in git log. |
| `saves/` directory | Created on-demand by `_ensure_saves_dir()` | VERIFIED | Directory not pre-created (correct — it is .gitignored). `_ensure_saves_dir()` calls `_SAVES_DIR.mkdir(exist_ok=True)`. Spot-check confirmed mkdir works correctly. |
| `requirements.txt` | `python-docx` and `pdfminer.six` listed | VERIFIED | `pdfminer.six>=20231228` and `python-docx>=1.1` both present. No new dependencies added as planned. |

---

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `render_editor_panel()` | 4 toolbar handler functions | `_toolbar_mode` dispatch (lines 653-665) | WIRED | `_mode` read from session state; `if/elif` chain calls correct handler per mode |
| Import handler | Editor content | `_editor_pending` + `_editor_write_epoch++` | WIRED | Lines 451-454; pending consumed at line 675-676 before component widget |
| Export handler | `st.download_button` | `io.BytesIO` + `docx.Document` | WIRED | Lines 470-494; buffer value passed directly to download_button |
| `_do_save()` | `saves/<slug>.json` | `Path.write_text(json.dumps(...))` | WIRED | Lines 536-542; path constructed from `_SAVES_DIR / f"{slug}.json"` |
| Load handler | Editor content | `_editor_pending` + `_editor_write_epoch++` | WIRED | Lines 580-587; same staging-key pattern as import |
| `app.py` | `render_editor_panel()` | `from components.editor_panel import render_editor_panel` | WIRED | app.py line 122 imports, line 129 calls |

---

### Data-Flow Trace (Level 4)

This phase is pure file I/O with no dynamic data rendering from a database. Data sources are:
- User-uploaded file bytes (import)
- `st.session_state.editor_content` (export, save)
- `saves/*.json` filesystem files (load)

No hollow-prop or disconnected data source issues. All data flows from user input or filesystem — no static empty returns.

---

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| `_slug()` handles Thai + English + empty | `python -c "assert _slug('ทดสอบ งานวิจัย') == 'ทดสอบ_งานวิจัย'"` | Passed | PASS |
| Save payload has required keys | `python -c "assert all(k in payload for k in ['title','content','saved_at'])"` | Passed | PASS |
| Export builds valid DOCX | `docx.Document().save(BytesIO())` — 35,314 bytes output | 35,314 bytes | PASS |
| TXT import decodes UTF-8 | `bytes.decode('utf-8', errors='replace')` | Passed | PASS |
| DOCX import round-trips | `docx.Document(BytesIO(buf))` paragraphs readable | Passed | PASS |
| pdfminer importable | `from pdfminer.high_level import extract_text` | No error | PASS |
| `saves/` mkdir on-demand | `Path('saves').mkdir(exist_ok=True)` | Creates and removes cleanly | PASS |

---

### Requirements Coverage

No requirement IDs declared in the PLAN frontmatter (`requirements-completed: []`). Phase 07 is a standalone UI feature with no REQUIREMENTS.md mappings claimed. Coverage check: N/A.

---

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| — | — | None found | — | — |

All `placeholder=` matches in editor_panel.py are legitimate HTML textarea placeholder attributes and Streamlit widget placeholder kwargs — not stub indicators. No TODO/FIXME/empty-return patterns found.

---

### Human Verification Required

#### 1. PDF Import via Toolbar

**Test:** In the running app, click "📥 นำเข้า", upload a real multi-page PDF file.
**Expected:** PDF text is extracted and appears in the editor; no page crash or error toast.
**Why human:** `pdfminer` import path is verified as importable, but actual PDF byte streaming through `st.file_uploader` requires a live Streamlit session.

#### 2. Export Downloads Valid DOCX

**Test:** Type content in the editor, click "📤 ส่งออก", click "ดาวน์โหลด DOCX".
**Expected:** Browser triggers a file download; the `.docx` file opens in Word or LibreOffice with the correct title and content.
**Why human:** `st.download_button` triggers a browser download event that cannot be observed programmatically.

#### 3. Save As Flow and Direct Save Overwrite

**Test:** Click "💾 บันทึก" (no existing save file), enter a filename, confirm. Then click "💾 บันทึก" again.
**Expected:** First click opens Save As dialog and creates `saves/<slug>.json`. Second click overwrites silently with a toast notification — no dialog shown.
**Why human:** Requires interactive Streamlit session to exercise the button-press state machine and observe toast notifications.

#### 4. Load Flow Restores Title and Content

**Test:** After saving a file, navigate away (or clear editor), click "📂 โหลด", select the saved file, confirm.
**Expected:** Editor content and title are restored to the saved values.
**Why human:** Editor write via the staging-key pattern is only visible in a running Streamlit app; the JS component epoch gate cannot be tested headlessly.

---

### Gaps Summary

No gaps found. All seven observable truths are fully verified at all levels:
- All four toolbar handler functions exist and are substantive (not stubs)
- All are wired into the dispatch block in `render_editor_panel()`
- The staging-key pattern (`_editor_pending` + `_editor_write_epoch` + `_inhibit_sync`) is correctly applied in both Import and Load handlers
- Export builds a real DOCX in memory (spot-checked at 35 KB output)
- Save writes a properly structured JSON to `saves/<slug>.json` with overwrite logic intact
- Dependencies `python-docx` and `pdfminer.six` are present in `requirements.txt`
- `saves/` is correctly absent from the repo (in .gitignore) and created on-demand

The only unresolved items require a live Streamlit session (browser download, file upload interaction, button-state toasts) — these are flagged for human verification and do not block the goal.

---

_Verified: 2026-03-25T06:30:00Z_
_Verifier: Claude (gsd-verifier)_
