"""All the choices for one document: image, crop, fields, OCR, verification, outputs."""

import streamlit as st

from app.ui.components.template_creator import template_creator
from app.ui.services.api_client import APIClientError, PipelineAPIClient

LANGUAGE_LABELS = {
    "amharic": "Amharic",
    "afaan_oromo": "Afaan Oromo",
    "english": "English",
}
CROP_LABELS = {
    "auto": "Crop automatically (detect text lines, find printed labels)",
    "template": "Crop using a template",
    "legacy": "Legacy OpenCV cropper (original crop.py, then find printed labels)",
}
LABEL_CROPS = ("auto", "legacy")  # crops that find fields by their printed labels
DEFAULT_FIELDS = {"id_card": ["name"], "land_certificate": ["landholder_name"]}


def document_options(
    client: PipelineAPIClient, document: str, title: str, catalog: dict
) -> tuple[dict | None, object]:
    """Returns (options for this document or None if skipped, uploaded file)."""
    info = catalog["documents"][document]
    if not st.toggle(f"Process the {title.lower()}", value=True, key=f"{document}_on"):
        return None, None

    image = st.file_uploader(
        f"{title} image", type=["png", "jpg", "jpeg"], key=f"{document}_image"
    )
    if image:
        st.image(image.getvalue(), use_container_width=True)
    language = st.selectbox(
        "Language",
        catalog["languages"],
        format_func=LANGUAGE_LABELS.get,
        key=f"{document}_language",
    )

    st.markdown("##### a) Crop")
    crop = st.radio(
        "How to find the fields",
        info["crop_modes"],
        format_func=CROP_LABELS.get,
        key=f"{document}_crop",
    )
    if crop in LABEL_CROPS and language not in info["auto_crop_languages"]:
        st.warning(
            f"{CROP_LABELS[crop].split(' (')[0]} has no {LANGUAGE_LABELS[language]} "
            "labels for this document; use a template."
        )
    template = None
    if crop == "template":
        template = _template_choice(client, document, info, image)

    st.markdown("##### b) Extraction")
    fields = st.multiselect(
        "Fields to extract",
        list(info["fields"]),
        default=DEFAULT_FIELDS[document],
        format_func=info["fields"].get,
        key=f"{document}_fields",
    )

    st.markdown("##### c) OCR")
    engine = st.selectbox(
        "OCR engine",
        list(catalog["ocr_engines"]),
        format_func=catalog["ocr_engines"].get,
        key=f"{document}_engine",
    )

    st.markdown("##### d) Verification")
    verify = st.multiselect(
        "Checks on this document",
        list(info["verifications"]),
        format_func=info["verifications"].get,
        key=f"{document}_verify",
        help="Fields a check needs are extracted automatically.",
    )

    st.markdown("##### e) Output")
    outputs = st.multiselect(
        "What to show",
        list(info["outputs"]),
        default=[f"field:{f}" for f in fields] + ["boxes"],
        format_func=info["outputs"].get,
        key=f"{document}_outputs",
    )
    return (
        {
            "language": language,
            "crop": crop,
            "template": template,
            "fields": fields,
            "ocr_engine": engine,
            "verify": verify,
            "outputs": outputs,
        },
        image,
    )


def _template_choice(client, document, info, image) -> str | None:
    # A template saved on the previous run: select it before the widgets exist,
    # since Streamlit forbids changing a widget's value after it is drawn.
    if saved := st.session_state.pop(f"{document}_saved_template", None):
        st.session_state[f"{document}_template_mode"] = "existing"
        st.session_state[f"{document}_template"] = saved
    try:
        templates = client.get_templates(document)
    except APIClientError as err:
        st.error(str(err))
        templates = []
    mode = st.radio(
        "Template",
        ["existing", "new"],
        format_func={
            "existing": "Choose a template",
            "new": "Create a template now",
        }.get,
        horizontal=True,
        key=f"{document}_template_mode",
    )
    if mode == "new":
        saved = template_creator(client, document, info["fields"], image)
        if saved:
            st.session_state[f"{document}_saved_template"] = saved
            st.rerun()
        return None
    if not templates:
        st.info("No templates yet for this document. Create one.")
        return None
    return st.selectbox("Template", templates, key=f"{document}_template")
