import sys
import os

# sys.path setup for backend service imports — MUST be before any backend imports
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend"))

import streamlit as st

# MUST be the absolute first Streamlit call — before any other st.* usage
st.set_page_config(
    page_title="WijaiWai",
    page_icon="pic/logo.jpeg",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# --- Section 1: Font injection (REQ-036) ---
# Prompt font for Thai text, Montserrat for English/headers
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Prompt:wght@300;400;600&family=Montserrat:wght@300;400;600&display=swap');

html, body, [class*="css"], .stApp {
    font-family: 'Prompt', 'Montserrat', sans-serif;
}

.stButton button,
.stSelectbox label,
.stTextArea label,
.stNumberInput label,
.stCheckbox label,
.stRadio label,
.stSlider label,
.stMultiSelect label,
.stDateInput label,
.stTimeInput label,
.stColorPicker label,
div[data-testid="stMarkdownContainer"],
div[data-testid="stCaptionContainer"],
.stTabs button,
div[data-testid="stHeader"],
div[data-testid="stSidebar"],
section[data-testid="stFileUploader"] label,
span, div {
    font-family: 'Prompt', 'Montserrat', sans-serif;
}

h1, h2, h3, h4, h5, h6 {
    font-family: 'Montserrat', 'Prompt', sans-serif !important;
}

code, pre, .stCode {
    font-family: 'Courier New', Courier, monospace !important;
}

* {
    font-family: 'Prompt', 'Montserrat', sans-serif !important;
}

h1, h2, h3, h4, h5, h6 {
    font-family: 'Montserrat', 'Prompt', sans-serif !important;
}

code, pre {
    font-family: 'Courier New', Courier, monospace !important;
}

/* Fix expander arrow icon: restore icon fonts that the wildcard rule overrides */
svg, svg *,
[data-testid="stExpander"] details summary span,
[data-testid="stExpander"] details summary svg {
    font-family: initial !important;
}
</style>
""", unsafe_allow_html=True)

# --- Section 2: Auth gate (REQ-038, REQ-040, REQ-041) ---
# st.login() reads OAuth credentials from .streamlit/secrets.toml — NOT from .env
# The redirect URI is /oauth2callback (hardcoded by Streamlit) — NOT /auth/callback
# Register http://localhost:8501/oauth2callback in Google Cloud Console
# WIJAIWAI_TEST_MODE=1 bypasses OAuth for automated testing only — never set in production
_TEST_MODE = os.environ.get("WIJAIWAI_TEST_MODE") == "1"
if not _TEST_MODE and not st.user.is_logged_in:
    # Splash screen with centered logo (REQ-035)
    _splash_left, splash_center, _splash_right = st.columns([1, 2, 1])
    with splash_center:
        st.image("pic/logo.jpeg", width=250)
        st.markdown("### เขียนงานวิจัยอย่างมีคุณภาพด้วย WijaiWai")
        st.button("เข้าสู่ระบบด้วย Google", on_click=st.login)
    st.stop()

# --- Section 3: Session initialization (once per session) ---
# Runs after auth gate passes — initializes Pinecone and loads document list
if "initialized" not in st.session_state:
    if not _TEST_MODE:
        from core.pinecone_client import get_index, verify_index
        from services.storage import list_documents
        idx = get_index()
        verify_index(idx)
        st.session_state.doc_list = list_documents()
    else:
        # WIJAIWAI_TEST_MODE: skip live API init — use empty state
        st.session_state.doc_list = []
    st.session_state.initialized = True

# --- Section 4: Header branding (REQ-033) ---
import base64 as _b64
with open("pic/header.png", "rb") as _f:
    _logo_b64 = _b64.b64encode(_f.read()).decode()
st.markdown(
    f'''<div style="display:flex; align-items:center; justify-content:center; gap:1rem; padding:0.4rem 0;">
        <img src="data:image/png;base64,{_logo_b64}" style="height:48px; width:auto;">
        <span style="font-size:1.35rem; color:#003087; font-family:Prompt,Montserrat,sans-serif; font-weight:600; white-space:nowrap;">เขียนงานวิจัยอย่างมีคุณภาพด้วย WijaiWai</span>
    </div>''',
    unsafe_allow_html=True,
)

# --- Three-column layout (1:3:2 ratio per REQ-032) ---
col_upload, col_editor, col_chat = st.columns([1, 3, 2])

from components.upload_panel import render_upload_panel
from components.editor_panel import render_editor_panel
from components.chat_panel import render_chat_panel

with col_upload:
    render_upload_panel()

with col_editor:
    render_editor_panel()

with col_chat:
    render_chat_panel()
