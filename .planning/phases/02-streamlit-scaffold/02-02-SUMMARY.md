---
phase: 02-streamlit-scaffold
plan: "02"
subsystem: auth
tags: [streamlit, google-oauth, fonts, branding, session-state]

# Dependency graph
requires:
  - phase: 02-01
    provides: app.py scaffold with set_page_config, sys.path setup, and three-column layout shell
provides:
  - Google OAuth 2.0 auth gate via st.login() blocking unauthenticated access
  - Splash screen with pic/logo.jpeg and Thai login button for unauthenticated users
  - Prompt + Montserrat Google Fonts injected globally via st.markdown CSS
  - Header branding with pic/header.jpeg and Thai caption for authenticated users
  - Session initialization: Pinecone verify + doc_list load on first authenticated run
affects:
  - 02-03 (upload panel — needs authenticated session state and doc_list initialized)
  - 03 (chat panel — depends on authenticated shell)
  - 04 (editor panel — depends on authenticated shell)

# Tech tracking
tech-stack:
  added: [authlib>=1.3.2 (required by st.login()), Google Fonts (Prompt + Montserrat via CDN)]
  patterns:
    - st.user.is_logged_in auth gate with st.stop() to block unauthenticated access
    - Splash screen via st.columns centering before st.stop()
    - Session init guarded by "initialized" not in st.session_state
    - Google Fonts @import via st.markdown(unsafe_allow_html=True) placed immediately after set_page_config

key-files:
  created: []
  modified:
    - app.py

key-decisions:
  - "st.login() reads from .streamlit/secrets.toml exclusively — not .env; this is non-negotiable with Streamlit native auth"
  - "Redirect URI is /oauth2callback (Streamlit hardcoded) — NOT /auth/callback; Google Cloud Console must register /oauth2callback"
  - "Font injection placed before auth gate so fonts apply to splash/login screen as well as authenticated app"
  - "Session init (Pinecone verify + list_documents) runs inside initialized guard — not in splash — so it only executes after successful auth"

patterns-established:
  - "Pattern: Auth gate — if not st.user.is_logged_in: show splash + st.button(on_click=st.login) + st.stop()"
  - "Pattern: Session init guard — if 'initialized' not in st.session_state: run startup checks, set flag True"
  - "Pattern: use_container_width=True for st.image() (use_column_width is deprecated)"

requirements-completed: [REQ-033, REQ-035, REQ-036, REQ-037, REQ-038, REQ-039, REQ-040, REQ-041, REQ-042]

# Metrics
duration: 3min
completed: "2026-03-24"
---

# Phase 2 Plan 02: Auth Gate + Branding Summary

**Google OAuth 2.0 auth gate via Streamlit native st.login(), splash screen with logo, Prompt/Montserrat font injection, and header branding — unauthenticated users see only the login splash; authenticated users get the full branded three-column shell**

## Performance

- **Duration:** ~3 min
- **Started:** 2026-03-24T02:20:09Z
- **Completed:** 2026-03-24T02:21:05Z
- **Tasks:** 1
- **Files modified:** 1

## Accomplishments

- Auth gate blocks unauthenticated access — splash screen shows pic/logo.jpeg centered with Thai login button that triggers st.login()
- Prompt (Thai) and Montserrat (English/headers) Google Fonts injected globally via CSS @import block before auth gate runs
- Authenticated users see pic/header.jpeg full-width with Thai caption, followed by three-column layout at 1:3:2
- Session initialization on first authenticated load: get_index() + verify_index() + list_documents() populates st.session_state.doc_list

## Task Commits

Each task was committed atomically:

1. **Task 1: Add font injection, auth gate, splash screen, and header branding** - `d72e84a` (feat)

## Files Created/Modified

- `app.py` - Added font CSS injection, auth gate with splash, session init block, header branding; three-column layout shell unchanged

## Decisions Made

- Font injection placed before the auth gate so splash screen also uses Prompt/Montserrat fonts
- Session init (Pinecone verify + list_documents) placed after auth gate and guarded by `initialized` key — runs exactly once per authenticated session
- OAuth credentials come from `.streamlit/secrets.toml` (st.login() requirement), not from `.env`; commented in code
- Redirect URI documented as `/oauth2callback` (Streamlit hardcoded path) — Google Cloud Console setup instructions in `user_setup` frontmatter of PLAN

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

- Automated verification check failed initially due to Windows encoding (cp874) — resolved by specifying `encoding='utf-8'` in open() call. Not a code issue; test infrastructure only.

## User Setup Required

**External services require manual configuration before auth will work:**

Google OAuth 2.0 setup:
1. Go to Google Cloud Console → APIs & Services → Credentials
2. Create OAuth 2.0 Client ID (Web application type)
3. Add Authorized redirect URI: `http://localhost:8501/oauth2callback`
4. Add Authorized JavaScript origin: `http://localhost:8501`
5. Copy client_id and client_secret to `.streamlit/secrets.toml` (copy from `.streamlit/secrets.toml.example`)

Verification: `streamlit run app.py` → click login → should redirect to Google → return to app showing header

## Next Phase Readiness

- Authenticated app shell is complete — plan 02-03 (upload panel) can proceed
- `st.session_state.doc_list` is initialized and ready for upload panel to render document list
- `st.session_state.initialized` guards Pinecone startup — no double-init risk
- Upload panel will slot into `col_upload` placeholder currently showing "อัปโหลดเอกสาร" header

---
*Phase: 02-streamlit-scaffold*
*Completed: 2026-03-24*
