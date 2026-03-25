---
phase: 01-backend-foundation
plan: 01
subsystem: api
tags: [fastapi, pinecone, pydantic, python, uvicorn, cors]

# Dependency graph
requires: []
provides:
  - FastAPI app factory with CORS and lifespan-based Pinecone verification
  - Pydantic Settings class loading all required env vars from .env
  - Pinecone singleton with create_index_for_model (multilingual-e5-large, 1024 dims) and startup dimension assertion
  - All Pydantic request/response models for the full API surface (VectorMetadata, SourceType, UploadResponse, NoteRequest, NoteResponse, DocumentInfo, DocumentListResponse, DeleteResponse, JobStatus, TitleUpdateRequest)
  - backend/ project structure with core/, models/, routers/, services/ packages
  - requirements.txt with all 13 pinned dependencies
  - .env.example template with all 5 required env vars
affects:
  - 01-backend-foundation (all subsequent plans import from core/ and models/)
  - 02+ phases (all backend services build on this skeleton)

# Tech tracking
tech-stack:
  added:
    - fastapi[standard]>=0.115,<1.0
    - uvicorn[standard]>=0.30,<1.0
    - httpx>=0.27,<1.0
    - pdfminer.six>=20231228
    - python-docx>=1.1,<2.0
    - pinecone>=5.0.0,<6.0
    - sse-starlette>=2.0,<3.0
    - python-multipart>=0.0.9
    - python-dotenv>=1.0,<2.0
    - pydantic>=2.0,<3.0
    - pydantic-settings>=2.0,<3.0
    - tenacity>=8.0,<10.0
    - python-magic>=0.4.27
  patterns:
    - Settings singleton via pydantic-settings BaseSettings loaded at module import
    - Pinecone client singleton initialized at module level in core/pinecone_client.py
    - FastAPI lifespan context manager for startup verification (not deprecated on_event)
    - CORS origins parsed from comma-separated env var string

key-files:
  created:
    - backend/main.py
    - backend/core/config.py
    - backend/core/pinecone_client.py
    - backend/models/schemas.py
    - backend/requirements.txt
    - backend/.env.example
    - backend/.gitignore
    - backend/core/__init__.py
    - backend/models/__init__.py
    - backend/routers/__init__.py
    - backend/services/__init__.py
  modified: []

key-decisions:
  - "Pinecone index created via create_index_for_model to auto-wire multilingual-e5-large (1024 dims) — avoids manual dimension mismatch"
  - "Startup dimension assertion (verify_index) fails fast if index has wrong dimension before any upsert"
  - "summary field in VectorMetadata truncated at ingest to <=500 chars per PITFALLS recommendation (40KB Pinecone metadata limit)"
  - "DocumentInfo includes upload_date field (ISO 8601) per REQ-012 sidebar display requirement"
  - "CORS_ORIGINS loaded as comma-separated string from env, split at app startup to support multiple origins"

patterns-established:
  - "Pattern 1: All env vars loaded via pydantic-settings Settings class — never import os.environ directly in feature code"
  - "Pattern 2: Pinecone client imported as singleton from core/pinecone_client.py — never instantiate Pinecone() in service code"
  - "Pattern 3: FastAPI lifespan used for startup/shutdown hooks — not deprecated @app.on_event"

requirements-completed: [REQ-014, REQ-034, REQ-035, REQ-037]

# Metrics
duration: 1min
completed: 2026-03-24
---

# Phase 1 Plan 01: Backend Foundation Skeleton Summary

**FastAPI skeleton with Pinecone client singleton (multilingual-e5-large, 1024 dims), pydantic-settings config, full Pydantic schema surface, and CORS-enabled app factory**

## Performance

- **Duration:** ~1 min
- **Started:** 2026-03-24T19:53:05Z
- **Completed:** 2026-03-24T19:54:34Z
- **Tasks:** 2
- **Files modified:** 11

## Accomplishments

- Backend directory structure with core/, models/, routers/, services/ Python packages
- FastAPI app factory in main.py with lifespan hook that verifies Pinecone index dimension at startup
- Pydantic Settings class with all required env vars (PINECONE_API_KEY, OPENTHAIGPT_API_KEY, PINECONE_INDEX_NAME, OPENTHAIGPT_URL, CORS_ORIGINS) plus tuning constants (MAX_FILE_SIZE_MB, CHUNK_SIZE, CHUNK_OVERLAP)
- Pinecone singleton with create_index_for_model (multilingual-e5-large) and dimension==1024 assertion
- All 10 Pydantic models defined for the full API surface including VectorMetadata with 7 fields and DocumentInfo with upload_date

## Task Commits

Each task was committed atomically:

1. **Task 1: Create backend project structure and dependency manifest** - `3fdc28b` (chore)
2. **Task 2: Create config, Pinecone client, schemas, and FastAPI app factory** - `cb1092d` (feat)

**Plan metadata:** `(docs commit follows)`

## Files Created/Modified

- `backend/main.py` - FastAPI app factory with CORS middleware and Pinecone lifespan verification
- `backend/core/config.py` - Pydantic Settings class loading all env vars
- `backend/core/pinecone_client.py` - Pinecone singleton with get_index() and verify_index() (dimension==1024 assertion)
- `backend/models/schemas.py` - All 10 Pydantic models (VectorMetadata, SourceType, UploadResponse, NoteRequest, NoteResponse, DocumentInfo, DocumentListResponse, DeleteResponse, JobStatus, TitleUpdateRequest)
- `backend/requirements.txt` - 13 pinned Python dependencies
- `backend/.env.example` - Template with 5 required env var keys
- `backend/.gitignore` - Excludes .env, __pycache__, .venv, summaries.json
- `backend/core/__init__.py`, `backend/models/__init__.py`, `backend/routers/__init__.py`, `backend/services/__init__.py` - Package init files

## Decisions Made

- Used `create_index_for_model` instead of `create_index` to auto-wire the 1024-dimension spec from multilingual-e5-large model — prevents the dimension mismatch pitfall documented in PITFALLS.md
- Startup assertion in `verify_index()` fails fast before accepting uploads if index has wrong dimension
- `summary` field in VectorMetadata documented as truncated to <=500 chars to avoid Pinecone's 40KB metadata limit
- `upload_date: str = ""` added to DocumentInfo per REQ-012 (sidebar shows upload date)
- CORS_ORIGINS parsed from comma-separated env var to support multiple origins without code changes

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None. All files passed Python syntax checks and all 32 acceptance criteria content checks passed.

Note: Full import verification (`from main import app`) requires a .env file with real Pinecone credentials since the Pinecone client is instantiated at module import time (singleton pattern). This is expected behavior — the app cannot start without valid credentials.

## User Setup Required

Before running the backend, copy `.env.example` to `.env` and fill in real API keys:

```bash
cp backend/.env.example backend/.env
# Edit backend/.env with:
# PINECONE_API_KEY=<your key>
# OPENTHAIGPT_API_KEY=<your key>
```

Then run:
```bash
cd backend && uvicorn main:app --host 0.0.0.0 --port 8000 --workers 1
```

## Next Phase Readiness

- Backend skeleton complete — core/, models/ packages ready for import by all subsequent plans
- Plan 02 (ingest service) can now import from `core.config`, `core.pinecone_client`, and `models.schemas`
- Plan 03 (routers) can register routers on the app instance in main.py
- No blockers

---
*Phase: 01-backend-foundation*
*Completed: 2026-03-24*
