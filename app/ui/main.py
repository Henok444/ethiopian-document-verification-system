import sys
from pathlib import Path

# Ensure project root is in sys.path so 'app' and 'src' packages can be imported
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st  # noqa: E402

from app.ui.components.result_card import render_loan_result  # noqa: E402
from app.ui.services.api_client import (  # noqa: E402
    APIClientError,
    VerificationAPIClient,
)

LANGUAGES = {"Amharic": "amharic", "Afaan Oromo": "afaan_oromo"}

st.set_page_config(
    page_title="Ethiopian Document Verification",
    page_icon="🇪🇹",
    layout="wide",
)

st.title("🇪🇹 Loan Collateral Verification")
st.caption(
    "Upload the borrower's Kebele ID and land certificate. The name is read from "
    "the ID using its kebele's template, the landholder name(s) from the land "
    "certificate, and the system checks that they match."
)

client = VerificationAPIClient()

# Fetched on every run so templates added with the template maker show up.
try:
    kebeles = client.get_kebeles()
except APIClientError as err:
    kebeles = []
    st.error(str(err))

id_col, land_col = st.columns(2)
with id_col:
    st.subheader("ID card")
    id_file = st.file_uploader("ID card image", type=["png", "jpg", "jpeg"])
    pick_col, refresh_col = st.columns([4, 1], vertical_alignment="bottom")
    with pick_col:
        kebele = st.selectbox(
            "Kebele that issued the ID",
            kebeles,
            index=None,
            placeholder="Choose a kebele" if kebeles else "No kebele templates yet",
        )
    with refresh_col:
        if st.button("Refresh", help="Reload the kebele list"):
            st.rerun()
    if not kebeles:
        st.info(
            "Create a kebele template first: rectify an ID with "
            "`uv run python -m src.cv_for_kebele_id.rectify_manual`, then draw the "
            "name box on it with `uv run python -m src.cv_for_kebele_id.template_maker`"
        )
    if id_file:
        st.image(id_file.getvalue(), use_container_width=True)

with land_col:
    st.subheader("Land certificate")
    land_file = st.file_uploader("Land certificate image", type=["png", "jpg", "jpeg"])
    land_language_label = st.selectbox("Land certificate language", list(LANGUAGES))
    if land_file:
        st.image(land_file.getvalue(), use_container_width=True)

if st.button("Verify", type="primary"):
    if not id_file or not land_file:
        st.error("Upload both the ID card and the land certificate.")
    elif not kebele:
        st.error("Choose the kebele that issued the ID card.")
    else:
        with st.spinner("Reading both documents (can take minutes)..."):
            try:
                st.session_state["loan_result"] = client.verify_loan(
                    id_image=(
                        id_file.name,
                        id_file.getvalue(),
                        id_file.type or "image/png",
                    ),
                    land_image=(
                        land_file.name,
                        land_file.getvalue(),
                        land_file.type or "image/png",
                    ),
                    land_language=LANGUAGES[land_language_label],
                    kebele=kebele,
                )
            except APIClientError as err:
                st.session_state.pop("loan_result", None)
                st.error(str(err))

if "loan_result" in st.session_state:
    st.divider()
    render_loan_result(st.session_state["loan_result"])
