# GSD Debug Knowledge Base

Resolved debug sessions. Used by `gsd-debugger` to surface known-pattern hypotheses at the start of new investigations.

---

## streamlit-user-is-logged-in-attributeerror — st.user.is_logged_in AttributeError caused by missing secrets.toml + unregistered OAuth redirect URI
- **Date:** 2026-03-24
- **Error patterns:** AttributeError, is_logged_in, st.user, secrets.toml, redirect_uri_mismatch, oauth2callback, Google OAuth, streamlit auth
- **Root cause:** Two sequential issues. (1) .streamlit/secrets.toml did not exist — Streamlit 1.55.0 only exposes st.user.is_logged_in when [auth] is present in secrets.toml. (2) After creating secrets.toml, Google OAuth returned 400 redirect_uri_mismatch because http://localhost:8501/oauth2callback was not registered in Google Cloud Console.
- **Fix:** (1) Create .streamlit/secrets.toml with flat [auth] structure (unnamed provider) matching st.login() call — NOT [auth.google] named-provider structure. (2) Register http://localhost:8501/oauth2callback as Authorized redirect URI in Google Cloud Console for the OAuth client ID.
- **Files changed:** .streamlit/secrets.toml
---

