"""Legal Knowledge Base — Streamlit frontend."""

import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(
    page_title="Legal Knowledge Base",
    page_icon="&books;",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --- Shutdown handling ---
# If a shutdown was triggered, take over the page immediately before
# Streamlit's websocket health-check shows a reconnection toast.
if st.session_state.get("_shutdown_triggered"):
    components.html(
        """
        <script>
        // Replace the entire parent document to suppress Streamlit's
        // reconnection / "connection error" UI.
        const doc = window.parent.document;
        doc.open();
        doc.write(`
        <!DOCTYPE html>
        <html>
        <head><title>Legal Knowledge Base — Shut Down</title></head>
        <body style="
            display:flex; align-items:center; justify-content:center;
            height:100vh; margin:0;
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background:#f8f9fa; color:#1a1a2e;
        ">
            <div style="text-align:center; max-width:460px; padding:2rem;">
                <h2 style="margin-bottom:0.5rem;">Legal Knowledge Base has been shut down.</h2>
                <p style="color:#555;">
                    All services have been stopped. You can close this browser tab.
                </p>
                <p style="color:#888; font-size:0.85rem; margin-top:2rem;">
                    To restart, run <code>./start.sh</code> again from your terminal.
                </p>
            </div>
        </body>
        </html>`);
        doc.close();
        </script>
        """,
        height=0,
    )
    st.stop()

st.title("Legal Knowledge Base")
st.caption("RAG-powered institutional memory for legal teams")

# Check API connection
try:
    from lkb_frontend.api_client import health_check
    health = health_check()
    st.sidebar.success(f"API connected (v{health['version']})")
except Exception:
    st.sidebar.error("API not connected. Make sure the backend is running.")

# --- Sidebar shutdown button ---
st.sidebar.divider()
if st.sidebar.button("Shutdown App", type="secondary"):
    try:
        from lkb_frontend.api_client import shutdown
        shutdown()
    except Exception:
        pass  # Server may already be terminating
    st.session_state["_shutdown_triggered"] = True
    st.rerun()

st.markdown("""
### Welcome

Use the sidebar to navigate:
- **Ask** — Ask questions about your legal knowledge base
- **Upload** — Add new documents to the knowledge base
- **Documents** — Browse and manage uploaded documents

Get started by uploading documents, then ask questions to retrieve answers
with source citations.
""")
