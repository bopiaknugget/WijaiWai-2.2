# Feature Research

**Domain:** RAG-based AI research assistant with rich text editor (Thai-language focus)
**Researched:** 2026-03-23
**Confidence:** MEDIUM-HIGH (core patterns from authoritative sources; Thai-specific UX from community sources)

---

## Feature Landscape

### Table Stakes (Users Expect These)

Features users assume exist. Missing these = product feels incomplete or broken.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Drag-and-drop + click-to-upload | Every modern file upload interface offers both; missing either frustrates users immediately | LOW | Support PDF, DOCX, TXT; highlight drop zone on drag hover; color/border change on hover |
| Per-file upload progress indicator | Users uploading research PDFs (often 10-50MB) need reassurance the file is processing | LOW-MEDIUM | Show spinner/progress bar; for operations >3s a progress bar beats a spinner alone |
| Distinct upload states: idle / uploading / processing / success / error | Users need to know when it's safe to leave the page or query the document | MEDIUM | "Uploading" (transfer) is separate from "Processing" (embedding pipeline); show both phases |
| Specific error messages | "Upload failed" is useless; "File exceeds 10MB" or "Unsupported format" lets user fix the problem | LOW | Cover: size limit exceeded, unsupported MIME type, network error, embedding failure |
| Document list in sidebar | Users need to see what's in their knowledge base; absence creates confusion about what the AI knows | LOW | Show title, file type badge, upload date; scrollable list |
| Delete document from knowledge base | Users accumulate test uploads; no delete = knowledge base grows unusable | LOW-MEDIUM | Requires deletion from both Pinecone namespace and metadata store; confirm before delete |
| Chat input that accepts questions | Core interaction loop; chat input with submit on Enter is assumed | LOW | Multi-line support; disable while AI is streaming |
| AI response displayed as chat bubble | Expected chat UX since 2023; deviating confuses users | LOW | User messages right-aligned, AI responses left-aligned is established convention |
| Citations / source document references per response | Users uploading their own documents expect to know which document the AI drew from | MEDIUM | List document titles used; this is what separates grounded RAG from hallucination-prone chat |
| Loading/streaming indicator while AI responds | Users expect to see the AI "thinking" or streaming; blank screen feels broken | LOW | Typing indicator or streaming SSE with partial text render |
| Thai-language UI text | Target users are Thai researchers; English-only UI creates friction | LOW | All labels, placeholders, buttons, error messages in Thai |
| Thai font (Sarabun) in editor | Thai researchers expect proper Thai typography; default browser fonts render Thai poorly | LOW-MEDIUM | Load Sarabun via Google Fonts; set as default; increase line-height (Thai needs ~1.7-1.8 vs 1.4 for Latin) |
| Bold and italic formatting in editor | Baseline rich text expectation for any research writing tool | LOW | Tiptap Bold + Italic marks; keyboard shortcuts Ctrl+B, Ctrl+I |

### Differentiators (Competitive Advantage)

Features that set Wijaiwai apart. Not universally expected, but high value for the target user.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| OpenThaiGPT as the AI backbone | Significantly stronger Thai language quality than GPT-4/Claude for Thai academic text; critical for correctness with Thai research | MEDIUM | Direct HTTP POST to `http://thaillm.or.th/api/openthaigpt/v1/chat/completions`; not OpenAI SDK |
| Reasoning / thinking display (`<think>` tags) | OpenThaiGPT emits `<think>...</think>` tags; showing the reasoning trace gives researchers insight into how conclusions were reached — differentiates from black-box chat | MEDIUM | Strip `<think>` content, render in a collapsible "Reasoning" section above the main response; collapsed by default to reduce visual noise |
| Highlight-to-prompt in the rich text editor | Researcher selects text they've written → sends it to AI with a command ("ขยายข้อความนี้") → AI returns expanded/rewritten text inline; cuts the copy-paste loop entirely | HIGH | Requires Tiptap floating toolbar or bubble menu appearing on text selection; AI result replaces or inserts after selection |
| Right-click empty space → AI insert prompt | Right-clicking blank area of editor shows context menu with "เพิ่มข้อมูลเกี่ยวกับ..."; AI content is inserted at cursor position grounded in the knowledge base | HIGH | Tiptap context menu extension + selection/cursor position tracking; passes surrounding paragraph as context |
| Auto-generated document title + editable before save | NotebookLM generates summaries but does not let users rename before saving; Wijaiwai lets researchers name documents how they think about them | MEDIUM | OpenThaiGPT generates title + summary on upload; title shown in editable input; user confirms or edits before the record is saved |
| Token usage display per response | Researchers on API-based tools care about cost awareness and response quality calibration | LOW | Extract `usage.total_tokens` from OpenThaiGPT response JSON; display as muted label under each AI bubble |
| Source type badge on documents | Distinguishing "uploaded PDF" from "pasted note" helps researchers recall provenance | LOW | `source_type` metadata stored in Pinecone; display as badge (PDF / DOCX / TXT / NOTE) in sidebar list |
| Fully offline knowledge base (no web retrieval) | For Thai academic work involving unpublished papers or sensitive data, researchers explicitly do NOT want the AI searching the web; guaranteed grounding in their own documents is a trust feature | LOW | Architecture enforces this; prominently communicate it in UI ("คำตอบจากเอกสารของคุณเท่านั้น") |
| Multilingual embedding (multilingual-e5-large) | Thai + English mixed documents retrieve correctly without degradation; most RAG demos use English-only embeddings and fail on Thai queries | MEDIUM | Pinecone Inference API handles this; no special UI needed but surfaces as quality differentiator |

### Anti-Features (Commonly Requested, Often Problematic)

Features that seem like good ideas but should be deliberately excluded from v1.

| Feature | Why Requested | Why Problematic | Alternative |
|---------|---------------|-----------------|-------------|
| Web scraping / live internet retrieval | "Can you also search the web for recent papers?" is a natural ask | Destroys the core value proposition (grounded in YOUR documents only); adds hallucination risk, legal grey area, massive scope increase | Surface the offline-only constraint as a feature ("ระบบตอบจากเอกสารที่คุณอัปโหลดเท่านั้น") |
| User authentication / multi-user accounts | "I want to share my notebook with a colleague" | Adds session management, row-level security, account recovery flows — weeks of work that don't validate the core RAG loop | Single-user personal tool; share by exporting the editor content |
| Real-time collaboration | Google Docs-style co-editing feels natural for research | Requires CRDT or OT infrastructure (Yjs, etc.) — an entire parallel project; conflicts with offline-first simplicity | Export to DOCX/PDF for handoff |
| Chat history persistence across sessions | "Can I reload yesterday's conversation?" | Requires a database for chat history, session IDs, and retrieval logic; knowledge base is the persistent layer | Knowledge base documents persist; chat is session-scoped (reload = fresh session) |
| Semantic chunking with local ML models | Better chunk quality than rule-based splitting | sentence-transformers or spaCy on Render Free Tier = OOM crashes; Thai word segmentation adds further complexity | Rule-based splitters (RecursiveCharacterTextSplitter with Thai-aware separators); Pinecone handles embedding quality |
| Document versioning / edit history | "I want to see my previous version of this PDF's extracted content" | Adds storage and diffing logic with no clear UX pattern for RAG context | Delete and re-upload updated document |
| Inline spell-check / grammar check (Thai) | Natural ask in a writing tool | Thai spell-check libraries are immature; no production-ready Thai grammar checker exists as of 2026; would require local model or external API | Let OpenThaiGPT's rewrite capabilities handle language quality when the user explicitly requests it |
| Export to PDF from editor | "I want to download my research as a PDF" | Browser-based PDF generation (Puppeteer, react-pdf) adds meaningful complexity and Render/Vercel constraints | Let users copy from the rich text editor to their document processor of choice; add as v1.x if users demand it |

---

## Feature Dependencies

```
[Document Ingest Pipeline]
    └──required by──> [Chat Agent / RAG Query]
                          └──required by──> [Highlight-to-Prompt in Editor]
                          └──required by──> [Right-click AI Insert in Editor]

[SSE / Polling for long-running operations]
    └──required by──> [Chat Agent streaming response]
    └──required by──> [Upload + Embedding pipeline progress]

[Auto-generated Title from OpenThaiGPT]
    └──enhances──> [Document List in Sidebar]
    └──depends on──> [Document Ingest Pipeline]

[Reasoning Display (<think> tags)]
    └──enhances──> [Chat Agent response]
    └──depends on──> [Chat Agent / RAG Query]

[Citations Section]
    └──depends on──> [Document Ingest Pipeline] (metadata: title, source_type stored at chunk level)
    └──depends on──> [Chat Agent / RAG Query] (retrieved chunk metadata passed through to response)

[Tiptap Rich Text Editor]
    └──required by──> [Highlight-to-Prompt]
    └──required by──> [Right-click AI Insert]
    └──required by──> [Sarabun Font Rendering]
    └──required by──> [Bold / Italic formatting]
```

### Dependency Notes

- **Chat requires Ingest**: The RAG query loop is meaningless without at least one document in Pinecone. Upload pipeline must be fully functional before chat is testable end-to-end.
- **Highlight-to-Prompt requires both Chat and Editor**: The AI call reuses the same RAG query path; the editor provides the text context. Both must be stable before wiring them together.
- **Citations require metadata at ingest time**: Document titles and `source_type` must be stored in Pinecone metadata at upload time. Retrofitting this after building chat is painful. Ingest pipeline must capture metadata upfront.
- **SSE is a cross-cutting concern**: Both the upload pipeline (embedding is slow) and the chat (LLM streaming) require SSE or polling. Implement once, reuse for both.

---

## MVP Definition

### Launch With (v1)

Minimum viable product — what's needed to validate the core RAG research assistant concept.

- [ ] PDF / DOCX / TXT upload with progress indicator and success/error states — without this, there is no knowledge base
- [ ] Paste raw text as manual note — covers researchers who copy-paste excerpts
- [ ] Document list sidebar with title, source_type badge — users need to see what the AI knows
- [ ] Delete document from knowledge base — without this, test uploads pollute the knowledge base permanently
- [ ] Auto-generated title editable before save — differentiator and core UX polish
- [ ] Chat input → RAG query → streaming AI response with citations — the core value loop
- [ ] Reasoning (`<think>` tags) displayed collapsibly above response — OpenThaiGPT-specific feature; show it from day one
- [ ] Token usage display — lightweight, high researcher trust value
- [ ] Tiptap rich text editor with Sarabun as default font and Bold/Italic — the writing workspace must be functional
- [ ] Highlight-to-prompt in editor — the primary AI-in-editor interaction
- [ ] Right-click empty space → AI insert prompt — the second AI-in-editor interaction
- [ ] Thai UI text throughout — non-negotiable for Thai researcher target audience
- [ ] SSE/polling for upload and chat — required by Vercel 10s limit; must be in v1 or nothing works in production

### Add After Validation (v1.x)

Features to add once the core loop is working and users have validated the concept.

- [ ] Export editor content to DOCX — add when users explicitly request a download workflow
- [ ] Keyboard shortcut for highlight-to-prompt (e.g., Ctrl+Shift+A) — add when power users emerge
- [ ] Batch upload (multiple files at once) — add when users report friction with single-file flow
- [ ] Document search/filter in sidebar — add when knowledge base grows past ~20 documents

### Future Consideration (v2+)

Features to defer until product-market fit is established.

- [ ] Export to PDF — significant complexity; validate demand first
- [ ] Offline mode (no internet required) — would require local LLM; contradicts current OpenThaiGPT API dependency
- [ ] Notebook organization (folders/tags) — useful at scale; overkill for single-user v1
- [ ] AI-suggested questions ("Ask me about...") based on uploaded document — NotebookLM does this; high polish but not core

---

## Feature Prioritization Matrix

| Feature | User Value | Implementation Cost | Priority |
|---------|------------|---------------------|----------|
| Document upload (PDF/DOCX/TXT) + progress | HIGH | MEDIUM | P1 |
| RAG chat with citations | HIGH | HIGH | P1 |
| Sarabun font + Thai UI | HIGH | LOW | P1 |
| SSE/polling for streaming | HIGH | MEDIUM | P1 |
| Document list + delete | HIGH | LOW | P1 |
| Tiptap editor (Bold/Italic) | HIGH | LOW | P1 |
| Auto-generated title (editable) | MEDIUM | MEDIUM | P1 |
| Reasoning display (`<think>` tags) | MEDIUM | LOW | P1 |
| Highlight-to-prompt in editor | HIGH | HIGH | P1 |
| Right-click AI insert in editor | HIGH | HIGH | P1 |
| Token usage display | LOW | LOW | P1 |
| Paste raw text as note | MEDIUM | LOW | P1 |
| Source type badge | LOW | LOW | P2 |
| Batch upload | MEDIUM | MEDIUM | P2 |
| Export to DOCX | MEDIUM | MEDIUM | P2 |
| Document search in sidebar | MEDIUM | LOW | P2 |
| AI-suggested questions | MEDIUM | MEDIUM | P3 |
| Export to PDF | MEDIUM | HIGH | P3 |

**Priority key:**
- P1: Must have for launch
- P2: Should have, add when possible
- P3: Nice to have, future consideration

---

## Competitor Feature Analysis

| Feature | NotebookLM (Google) | Perplexity Spaces | Wijaiwai |
|---------|---------------------|-------------------|----------|
| Knowledge base | Upload PDFs, Docs, URLs, YouTube; source panel with toggle | Upload files + web search hybrid | Upload PDF/DOCX/TXT + paste note; offline only |
| Citation style | Inline passage citations with jump-to-source | Web URL citations with favicon | Document title list per response; source_type badge |
| AI model | Gemini 2.5 | Perplexity's own model | OpenThaiGPT (Thai-optimized) |
| Thai language quality | Adequate but not specialized | Poor on Thai academic text | First-class (purpose-built for Thai) |
| Reasoning display | Not shown to user | Not shown to user | `<think>` tag content shown collapsibly |
| Rich text editor | Not present; separate Studio for audio | Not present | Full Tiptap editor with AI integration |
| Highlight-to-AI | Not present | Not present | Core feature (floating toolbar on selection) |
| Offline/private | Cloud-only; data sent to Google | Cloud-only | Offline RAG; no web retrieval |
| Delete documents | Yes, via source panel | Yes, via space management | Yes, with confirmation |
| Token visibility | Not shown | Not shown | Token count per response |
| Price | Free (50 sources) / Plus ($20/mo) | Pro ($20/mo) | Self-hosted (API key costs only) |

---

## Thai Language Specific Considerations

These are not "features" in the product sense but implementation constraints that affect every feature.

### Line Height in Editor and Chat
Thai script stacks vowel marks and tone marks vertically above and below consonants. At the same font size, Thai text requires larger line-height than Latin to prevent stacking marks from overlapping the line above. **Recommended: `line-height: 1.75` for editor body text with Sarabun at 16px.** Standard Latin line-height of 1.4 will produce illegible stacked-character collisions.

### Word Segmentation for Chunking
Thai has no spaces between words. Standard English text splitters split on whitespace, which produces incorrect chunks for Thai text. **Prevention:** Use RecursiveCharacterTextSplitter with Thai-aware separators (sentence-ending punctuation, paragraph breaks) rather than whitespace. PyThaiNLP provides word tokenization if finer-grained chunking is needed, but its RAM footprint must be assessed for Render Free Tier.

### Embedding Model Choice
`multilingual-e5-large` (Pinecone Inference API) is explicitly trained on Thai. This is the correct choice. English-only models (e.g., `text-embedding-ada-002`) produce degraded retrieval quality for Thai queries against Thai documents.

### Font Loading Strategy
Sarabun is available via Google Fonts (`https://fonts.googleapis.com/css2?family=Sarabun:wght@400;600;700&display=swap`). Load at application level, not per-component. Thai researchers may have Sarabun installed locally; the `display=swap` parameter prevents FOUT blocking rendering.

### UI Copy
All interface text must be Thai. Placeholder text, button labels, error messages, and empty states must be written in Thai from the start — retrofitting translations is error-prone. Key strings:
- Upload prompt: "ลากไฟล์มาวางที่นี่ หรือคลิกเพื่อเลือกไฟล์"
- Empty chat: "ถามคำถามเกี่ยวกับเอกสารของคุณ..."
- Empty editor: "เริ่มเขียนที่นี่ หรือคลิกขวาเพื่อใช้ AI..."
- Knowledge base only notice: "คำตอบจากเอกสารของคุณเท่านั้น"

---

## Sources

- [ShapeofAI — Citation UX Patterns](https://www.shapeof.ai/patterns/citations) — inline highlight, direct quotation, multi-source reference, and lightweight link patterns
- [Tiptap Content AI — AI Toolkit Overview](https://tiptap.dev/docs/content-ai/capabilities/ai-toolkit/overview) — selection-aware AI operations, floating toolbar, change management workflow
- [Tiptap — Floating Toolbar Component](https://tiptap.dev/docs/ui-components/components/floating-toolbar) — floating element positioning relative to selection
- [Uploadcare — File Uploader UX Best Practices](https://uploadcare.com/blog/file-uploader-ux-best-practices/) — drag-and-drop, progress states, error handling
- [Beyond English: Implementing a multilingual RAG solution (Towards Data Science)](https://towardsdatascience.com/beyond-english-implementing-a-multilingual-rag-solution-12ccba0428b6/) — rule-based splitters for non-Latin scripts, multilingual embedding model selection
- [NotebookLM Complete Guide (Oct 2025)](https://medium.com/@shivashanker7337/notebooklm-the-complete-guide-updated-october-2025-1c9ebf5c14f6) — source panel, toggle, summary generation patterns
- [NotebookLM vs Perplexity comparison (Elephas)](https://elephas.app/blog/notebooklm-vs-perplexity) — knowledge base management UX comparison
- [W3C Thai Script Resources](https://www.w3.org/International/sealreq/thai/) — Thai line-height, letter-spacing, grapheme cluster considerations
- [Sarabun — Google Fonts](https://fonts.google.com/specimen/Sarabun) — font availability and loading
- [OpenAI Community — Showing `<think>` reasoning to users in RAG](https://community.openai.com/t/showing-reasoning-texts-or-think-or-chain-of-thoughts-to-users-in-my-rag/1318103) — practical patterns for surfacing reasoning traces
- [Lollypop Design — Progress Indicator Design 2025](https://lollypop.design/blog/2025/november/progress-indicator-design/) — spinner vs progress bar thresholds, multi-phase upload states

---

*Feature research for: RAG-based AI research assistant (Thai) — Wijaiwai*
*Researched: 2026-03-23*
