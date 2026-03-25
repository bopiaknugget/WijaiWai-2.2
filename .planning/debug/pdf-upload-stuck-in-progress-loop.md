---
status: investigating
trigger: "PDF upload interface keeps looping on 'กำลังอ่านไฟล์' and 'กำลังประมวลผล' without completing"
created: 2026-03-25T00:00:00Z
updated: 2026-03-25T00:00:00Z
symptoms_prefilled: true
---

## Current Focus

hypothesis: unknown — gathering initial evidence
test: read upload_panel.py, ingest.py, config.py, and Pinecone docs
expecting: find where pipeline gets stuck or progress never reaches 100%
next_action: read all key files in parallel

## Symptoms

expected: User uploads a PDF file → app processes it (parse → chunk → embed → upsert to Pinecone) → shows success and document appears in doc list
actual: Interface loops repeatedly showing 'กำลังอ่านไฟล์' (reading file) and 'กำลังประมวลผล' (processing) without ever completing or showing an error
errors: No specific error message — progress indicators keep repeating
reproduction: Upload any PDF file via the upload panel
started: Unknown — may never have worked or regressed recently

## Eliminated

(none yet)

## Evidence

(none yet)

## Resolution

root_cause:
fix:
verification:
files_changed: []
