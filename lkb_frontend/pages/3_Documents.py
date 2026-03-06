"""Documents — Browse and manage uploaded documents."""

import streamlit as st

from lkb_frontend.api_client import delete_document, get_tag_options, list_documents

st.set_page_config(page_title="Documents - Legal Knowledge Base", layout="wide")
st.title("Document Library")

# Filters
try:
    tag_options = get_tag_options()
    doc_types = ["All"] + tag_options.get("document_types", [])
    practice_areas = ["All"] + tag_options.get("practice_areas", [])
except Exception:
    doc_types = ["All"]
    practice_areas = ["All"]

col1, col2, col3 = st.columns(3)
with col1:
    doc_type_filter = st.selectbox("Document Type", doc_types)
with col2:
    practice_area_filter = st.selectbox("Practice Area", practice_areas)
with col3:
    status_filter = st.selectbox("Status", ["All", "ready", "pending", "processing", "error"])

# Fetch documents
filters = {}
if doc_type_filter != "All":
    filters["document_type"] = doc_type_filter
if practice_area_filter != "All":
    filters["practice_area"] = practice_area_filter
if status_filter != "All":
    filters["status"] = status_filter

try:
    result = list_documents(**filters)
    documents = result.get("documents", [])
    total = result.get("total", 0)
except Exception as e:
    st.error(f"Failed to load documents: {e}")
    documents = []
    total = 0

st.caption(f"{total} document(s) found")

if not documents:
    st.info("No documents yet. Go to the Upload page to add documents.")
else:
    for doc in documents:
        status_emoji = {
            "ready": "=",
            "pending": "~",
            "processing": ">",
            "error": "!",
        }.get(doc["status"], "?")

        with st.expander(
            f"[{status_emoji}] {doc['original_filename']} "
            f"({doc['document_type']} | {doc['practice_area']})"
        ):
            col_a, col_b = st.columns(2)
            with col_a:
                st.markdown(f"**Status:** {doc['status']}")
                st.markdown(f"**Type:** {doc['document_type']}")
                st.markdown(f"**Practice Area:** {doc['practice_area']}")
                if doc.get("deal_matter_name"):
                    st.markdown(f"**Deal/Matter:** {doc['deal_matter_name']}")

            with col_b:
                st.markdown(f"**Chunks:** {doc['chunk_count']}")
                st.markdown(f"**Size:** {doc['file_size_bytes'] / 1024:.1f} KB")
                st.markdown(f"**Uploaded:** {doc['uploaded_at'][:10]}")
                if doc.get("tags"):
                    st.markdown(f"**Tags:** {', '.join(doc['tags'])}")

            if st.button(f"Delete", key=f"delete_{doc['id']}"):
                try:
                    delete_document(doc["id"])
                    st.success(f"Deleted '{doc['original_filename']}'")
                    st.rerun()
                except Exception as e:
                    st.error(f"Delete failed: {e}")
