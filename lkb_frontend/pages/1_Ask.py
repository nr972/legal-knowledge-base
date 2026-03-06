"""Ask — Q&A interface for the legal knowledge base."""

import streamlit as st

from lkb_frontend.api_client import ask_question, get_tag_options

st.set_page_config(page_title="Ask - Legal Knowledge Base", layout="wide")
st.title("Ask the Knowledge Base")

# Load filter options
try:
    tag_options = get_tag_options()
    doc_types = ["All"] + tag_options.get("document_types", [])
    practice_areas = ["All"] + tag_options.get("practice_areas", [])
except Exception:
    doc_types = ["All"]
    practice_areas = ["All"]

# Filters in sidebar
with st.sidebar:
    st.subheader("Filters")
    doc_type_filter = st.selectbox("Document Type", doc_types)
    practice_area_filter = st.selectbox("Practice Area", practice_areas)
    deal_filter = st.text_input("Deal/Matter Name (optional)")
    top_k = st.slider("Number of sources", 1, 20, 10)

# Question input
question = st.text_area(
    "What would you like to know?",
    placeholder="e.g., What indemnity cap did we agree to in the Acme deal?",
    height=100,
)

if st.button("Ask", type="primary") and question:
    filters = {}
    if doc_type_filter != "All":
        filters["document_type"] = doc_type_filter
    if practice_area_filter != "All":
        filters["practice_area"] = practice_area_filter
    if deal_filter:
        filters["deal_matter_name"] = deal_filter

    with st.spinner("Searching knowledge base and generating answer..."):
        try:
            result = ask_question(question, top_k=top_k, **filters)

            # Display answer
            st.markdown("### Answer")
            st.markdown(result["answer"])

            # Display sources
            if result["sources"]:
                st.markdown(f"### Sources ({result['source_count']} found)")
                for i, source in enumerate(result["sources"], 1):
                    score_pct = source["relevance_score"] * 100
                    with st.expander(
                        f"Source {i}: {source['document_name']} "
                        f"(relevance: {score_pct:.0f}%)"
                    ):
                        st.markdown(f"**Type:** {source['document_type']}")
                        st.markdown(f"**Practice Area:** {source['practice_area']}")
                        st.text(source["chunk_content"])
            else:
                st.info("No sources found. Try uploading relevant documents first.")

        except Exception as e:
            st.error(f"Error: {e}")
