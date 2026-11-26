"""Create a template inside the UI: rectify, then place a box per field with sliders."""

import base64

import cv2
import numpy as np
import streamlit as st

from app.ui.services.api_client import APIClientError, PipelineAPIClient

PAGE_SHAPES = {
    "id_card": "ID card",
    "a4_portrait": "A4 portrait",
    "a4_landscape": "A4 landscape",
}
DEFAULT_SHAPE = {"id_card": "id_card", "land_certificate": "a4_landscape"}


def _decode(b64: str) -> np.ndarray:
    return cv2.imdecode(
        np.frombuffer(base64.b64decode(b64), np.uint8), cv2.IMREAD_COLOR
    )


def _preview(page: np.ndarray, boxes: dict[str, tuple[float, float, float, float]]):
    vis = page.copy()
    h, w = vis.shape[:2]
    for field, (x1, y1, x2, y2) in boxes.items():
        p1, p2 = (round(x1 * w), round(y1 * h)), (round(x2 * w), round(y2 * h))
        cv2.rectangle(vis, p1, p2, (0, 0, 255), 2)
        cv2.putText(vis, field, (p1[0], max(p1[1] - 4, 12)), 0, 0.5, (0, 0, 255), 1)
    return cv2.cvtColor(vis, cv2.COLOR_BGR2RGB)


def template_creator(
    client: PipelineAPIClient,
    document: str,
    field_labels: dict[str, str],
    document_file,
) -> str | None:
    """Returns the saved template's name, or None until it is saved."""
    key = f"{document}_new_template"
    st.caption(
        "The image is rectified exactly as the pipeline will rectify every document, "
        "so the boxes you place line up. (To draw with the mouse instead: "
        "`uv run python -m src.tools.template_maker`.)"
    )
    reference = st.file_uploader(
        "Reference image (leave empty to use the document uploaded above)",
        type=["png", "jpg", "jpeg"],
        key=f"{key}_reference",
    )
    reference = reference or document_file
    shape = st.selectbox(
        "Page shape",
        list(PAGE_SHAPES),
        index=list(PAGE_SHAPES).index(DEFAULT_SHAPE[document]),
        format_func=PAGE_SHAPES.get,
        key=f"{key}_shape",
    )
    if st.button(
        "Rectify reference image", key=f"{key}_rectify", disabled=not reference
    ):
        try:
            st.session_state[key] = client.rectify(
                (reference.name, reference.getvalue(), reference.type or "image/png"),
                shape,
            )
        except APIClientError as err:
            st.error(str(err))
    rectified = st.session_state.get(key)
    if not rectified:
        st.info("Upload a reference image and rectify it to start placing boxes.")
        return None
    if not rectified["corners_found"]:
        st.warning("No document corners were found; the image was only resized.")

    page = _decode(rectified["image"])
    fields = st.multiselect(
        "Fields this template marks",
        list(field_labels),
        format_func=field_labels.get,
        key=f"{key}_fields",
    )
    boxes = {}
    for field in fields:
        st.markdown(f"**{field_labels[field]}** box (percent of the page)")
        left, right = st.columns(2)
        x = left.slider(
            "Left → right", 0.0, 100.0, (10.0, 60.0), 0.5, key=f"{key}_{field}_x"
        )
        y = right.slider(
            "Top → bottom", 0.0, 100.0, (10.0, 20.0), 0.5, key=f"{key}_{field}_y"
        )
        if x[1] > x[0] and y[1] > y[0]:
            boxes[field] = (x[0] / 100, y[0] / 100, x[1] / 100, y[1] / 100)
    st.image(
        _preview(page, boxes),
        caption="Rectified page with the boxes",
        use_container_width=True,
    )

    name = st.text_input("Template name", key=f"{key}_name")
    overwrite = st.checkbox(
        "Replace a template with the same name", key=f"{key}_overwrite"
    )
    if st.button(
        "Save template", key=f"{key}_save", disabled=not (name.strip() and boxes)
    ):
        try:
            client.save_template(
                {
                    "name": name.strip(),
                    "document": document,
                    "page_size": rectified["page_size"],
                    "fields": boxes,
                    "overwrite": overwrite,
                }
            )
        except APIClientError as err:
            st.error(str(err))
            return None
        st.success(f"Saved template '{name.strip()}'")
        st.session_state.pop(key, None)
        return name.strip()
    return None
