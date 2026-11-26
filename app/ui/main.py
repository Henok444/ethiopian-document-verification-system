import sys
from pathlib import Path

# Ensure the project root is importable so 'app' resolves under `streamlit run`.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st  # noqa: E402

from app.ui.components.document_options import document_options  # noqa: E402
from app.ui.components.results import render_results  # noqa: E402
from app.ui.services.api_client import APIClientError, PipelineAPIClient  # noqa: E402

st.set_page_config(page_title="Document Verification", page_icon="🇪🇹", layout="wide")
st.title("Lersha Document Verification")
st.caption(
    "Choose, for each document, how to crop, which fields to extract, which OCR "
    "to use, what to verify, and what to show; then choose the cross-checks."
)

client = PipelineAPIClient()
try:
    catalog = client.get_options()
except APIClientError as err:
    st.error(str(err))
    st.stop()

id_tab, land_tab, cross_tab = st.tabs(
    ["1. ID card", "2. Land certificate", "3. Cross-verification & run"]
)
with id_tab:
    id_options, id_file = document_options(client, "id_card", "ID card", catalog)
with land_tab:
    land_options, land_file = document_options(
        client, "land_certificate", "Land certificate", catalog
    )
with cross_tab:
    both = id_options is not None and land_options is not None
    cross = st.multiselect(
        "Cross-checks between the two documents",
        list(catalog["cross"]),
        default=list(catalog["cross"]) if both else [],
        format_func=catalog["cross"].get,
        disabled=not both,
        help="Needs both documents.",
    )

    def as_upload(file):
        return file and (file.name, file.getvalue(), file.type or "image/png")

    if st.button("Run", type="primary"):
        missing = [
            title
            for title, opts, file in (
                ("ID card", id_options, id_file),
                ("land certificate", land_options, land_file),
            )
            if opts is not None and file is None
        ]
        if id_options is None and land_options is None:
            st.error("Turn on at least one document.")
        elif missing:
            st.error(f"Upload the {' and '.join(missing)} image.")
        else:
            with st.spinner("Running (OCR on CPU can take a few minutes)..."):
                try:
                    st.session_state["result"] = client.run(
                        {
                            "id_card": id_options,
                            "land_certificate": land_options,
                            "cross": cross if both else [],
                        },
                        as_upload(id_file),
                        as_upload(land_file),
                    )
                except APIClientError as err:
                    st.session_state.pop("result", None)
                    st.error(str(err))

if "result" in st.session_state:
    st.divider()
    render_results(st.session_state["result"])
