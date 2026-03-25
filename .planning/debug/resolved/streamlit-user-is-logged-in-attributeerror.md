---
status: resolved
trigger: "AttributeError: st.user has no attribute 'is_logged_in' at app.py line 41 when running streamlit run app.py"
created: 2026-03-24T00:00:00Z
updated: 2026-03-24T02:00:00Z
---

## Current Focus

hypothesis: RESOLVED — both root causes confirmed and fixed
test: N/A
expecting: N/A
next_action: archive session

## Symptoms

expected: App launches and shows Google OAuth login screen
actual: Crash with AttributeError: st.user has no attribute "is_logged_in"
errors: |
  AttributeError: st.user has no attribute "is_logged_in".
  File "app.py", line 41, in <module>
      if not st.user.is_logged_in:
  File "streamlit/user_info.py", line 663, in __getattr__
      raise AttributeError(f'st.user has no attribute "{key}".')
reproduction: Run `streamlit run app.py` in project root
started: First run after Phase 2 implementation

## Eliminated

- hypothesis: st.user.is_logged_in is not supported in Streamlit 1.55.0
  evidence: Streamlit 1.55.0 UserInfoProxy source at line 555 explicitly documents is_logged_in as an attribute. It IS supported but only when [auth] is in secrets.toml.
  timestamp: 2026-03-24

## Evidence

- timestamp: 2026-03-24
  checked: streamlit version
  found: 1.55.0 installed
  implication: is_logged_in IS available in this version — not a version issue

- timestamp: 2026-03-24
  checked: dir(st.user) output
  found: ['get', 'items', 'keys', 'to_dict', 'tokens', 'values'] — no is_logged_in
  implication: st.user is in "auth not configured" mode

- timestamp: 2026-03-24
  checked: streamlit/user_info.py UserInfoProxy docstring line 556-558
  found: "is_logged_in: For a locally running app, this attribute is only available when authentication (st.login()) is configured in secrets.toml. Otherwise, it does not exist."
  implication: The attribute is gated on [auth] being present in secrets.toml

- timestamp: 2026-03-24
  checked: .streamlit/ directory contents
  found: only secrets.toml.example — no secrets.toml exists
  implication: ROOT CAUSE — Streamlit has no [auth] config, so is_logged_in is not exposed

- timestamp: 2026-03-24
  checked: secrets.toml.example and CLAUDE.md
  found: example uses flat [auth] with client_id/client_secret/server_metadata_url; CLAUDE.md spec uses [auth.google] named-provider structure; app.py calls st.login() with no provider arg (unnamed provider path)
  implication: Need flat [auth] structure (unnamed provider) to match st.login() call in app.py

- timestamp: 2026-03-24
  checked: .streamlit/secrets.toml (current)
  found: redirect_uri = "http://localhost:8501/oauth2callback" — matches CLAUDE.md spec exactly
  implication: secrets.toml is correct, not the source of the mismatch

- timestamp: 2026-03-24
  checked: streamlit/auth_util.py get_redirect_uri() source (lines 129-148)
  found: Streamlit reads redirect_uri directly from secrets.toml and passes it verbatim to the OAuth client — no transformation. Value sent to Google is exactly http://localhost:8501/oauth2callback
  implication: The error is NOT caused by code sending the wrong URI. The URI is correct on the app side. The mismatch is that Google Cloud Console does not have this URI registered as an Authorized redirect URI.

- timestamp: 2026-03-24
  checked: app.py OAuth call (line 47)
  found: st.button("เข้าสู่ระบบด้วย Google", on_click=st.login) — no override of redirect URI
  implication: No code change is needed. This is purely a Google Cloud Console configuration gap.

- timestamp: 2026-03-24
  checked: Google Cloud Console — user confirmed action complete
  found: http://localhost:8501/oauth2callback added to Authorized redirect URIs for client ID 520199895556-coas22gmngre1uejuko3fol6p42155g8.apps.googleusercontent.com
  implication: Both root causes resolved. OAuth flow can now complete end-to-end.

## Resolution

root_cause: Two sequential issues. (1) .streamlit/secrets.toml did not exist — Streamlit 1.55.0 only exposes st.user.is_logged_in when [auth] is present in secrets.toml. Fixed by creating the file. (2) After that fix, Google OAuth returned 400 redirect_uri_mismatch because http://localhost:8501/oauth2callback was not registered as an Authorized redirect URI in Google Cloud Console for client ID 520199895556-coas22gmngre1uejuko3fol6p42155g8.apps.googleusercontent.com.
fix: (1) Created .streamlit/secrets.toml with correct flat [auth] structure (unnamed provider) matching st.login() call in app.py. (2) User registered http://localhost:8501/oauth2callback as an Authorized redirect URI in Google Cloud Console.
verification: User confirmed Google Cloud Console action complete. secrets.toml exists with correct redirect_uri. Streamlit passes it verbatim — no code transformation. Both fixes in place.
files_changed: [.streamlit/secrets.toml]
