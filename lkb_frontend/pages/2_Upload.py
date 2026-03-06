"""Upload — Document upload with smart tag suggestions."""

import streamlit as st

from lkb_frontend.api_client import confirm_document, get_tag_options, upload_document

st.set_page_config(page_title="Upload - Legal Knowledge Base", layout="wide")
st.title("Upload Document")

# Load tag options
try:
    tag_options = get_tag_options()
    doc_types = tag_options.get("document_types", [])
    practice_areas = tag_options.get("practice_areas", [])
except Exception:
    doc_types = ["other"]
    practice_areas = ["other"]

# File uploader
uploaded_file = st.file_uploader(
    "Choose a document",
    type=["pdf", "docx", "txt", "md"],
    help="Supported formats: PDF, Word (.docx), Text (.txt), Markdown (.md)",
)

if uploaded_file is not None:
    st.info(f"File: **{uploaded_file.name}** ({uploaded_file.size / 1024:.1f} KB)")

    if "upload_result" not in st.session_state:
        with st.spinner("Uploading and analyzing document..."):
            try:
                result = upload_document(uploaded_file.getvalue(), uploaded_file.name)
                st.session_state.upload_result = result
            except Exception as e:
                st.error(f"Upload failed: {e}")
                st.stop()

    result = st.session_state.upload_result
    suggestion = result.get("suggested_tags", {})

    st.markdown("### Confirm Document Metadata")
    st.caption(
        "We've analyzed your document and pre-filled suggestions. "
        "Review and edit as needed, then confirm."
    )

    confidence = suggestion.get("confidence", 0)
    if confidence > 0:
        st.progress(confidence, text=f"Classification confidence: {confidence:.0%}")

    col1, col2 = st.columns(2)

    with col1:
        suggested_doc_type = suggestion.get("document_type", "other")
        doc_type_idx = doc_types.index(suggested_doc_type) if suggested_doc_type in doc_types else 0
        document_type = st.selectbox("Document Type *", doc_types, index=doc_type_idx)

        suggested_pa = suggestion.get("practice_area", "other")
        pa_idx = practice_areas.index(suggested_pa) if suggested_pa in practice_areas else 0
        practice_area = st.selectbox("Practice Area *", practice_areas, index=pa_idx)

    with col2:
        suggested_deal = suggestion.get("deal_matter_name", "") or ""
        deal_matter_name = st.text_input("Deal/Matter Name", value=suggested_deal)

        suggested_tags = suggestion.get("tags", [])
        tags_str = st.text_input(
            "Tags (comma-separated)",
            value=", ".join(suggested_tags) if suggested_tags else "",
            help="e.g., indemnity, liability cap, saas agreement",
        )

    if st.button("Confirm & Process", type="primary"):
        tags = [t.strip() for t in tags_str.split(",") if t.strip()] if tags_str else []

        metadata = {
            "document_type": document_type,
            "practice_area": practice_area,
            "tags": tags,
            "deal_matter_name": deal_matter_name or None,
        }

        with st.spinner("Processing document (chunking, embedding, indexing)..."):
            try:
                doc = confirm_document(result["id"], metadata)
                st.success(
                    f"Document processed successfully! "
                    f"{doc['chunk_count']} chunks created using {doc['chunking_method']} method."
                )
                # Clear upload state for next upload
                del st.session_state.upload_result
            except Exception as e:
                st.error(f"Processing failed: {e}")
