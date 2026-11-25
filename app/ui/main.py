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
    "Upload the borrower's ID card and land certificate. Both are read with OCR, "
    "verified, and the borrower is checked against the registered landholder(s)."
)

client = VerificationAPIClient()

id_col, land_col = st.columns(2)
with id_col:
    st.subheader("ID card")
    id_file = st.file_uploader("ID card image", type=["png", "jpg", "jpeg"])
    id_language_label = st.selectbox("ID card language", list(LANGUAGES))
    use_id_template = st.toggle(
        "Use Fayda template for the ID",
        value=False,
        help="Crop fixed field boxes (Fayda National ID) instead of reading lines.",
    )
    if id_file:
        st.image(id_file.getvalue(), use_container_width=True)

with land_col:
    st.subheader("Land certificate")
    land_file = st.file_uploader("Land certificate image", type=["png", "jpg", "jpeg"])
    land_language_label = st.selectbox("Land certificate language", list(LANGUAGES))
    if land_file:
        st.image(land_file.getvalue(), use_container_width=True)

woreda = st.text_input("Woreda on the application (optional)")

if st.button("Verify", type="primary"):
    if not id_file or not land_file:
        st.error("Upload both the ID card and the land certificate.")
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
                    id_language=LANGUAGES[id_language_label],
                    use_id_template=use_id_template,
                    woreda=woreda.strip() or None,
                )
            except APIClientError as err:
                st.session_state.pop("loan_result", None)
                st.error(str(err))

if "loan_result" in st.session_state:
    st.divider()
    render_loan_result(st.session_state["loan_result"])
