"""Show a run's results: only what was chosen as output."""

import base64

import streamlit as st

_ICONS = {"passed": "✅", "failed": "❌", "needs_review": "⚠️"}
_BANNERS = {
    "passed": (st.success, "✅ PASSED"),
    "failed": (st.error, "❌ FAILED"),
    "needs_review": (st.warning, "⚠️ HUMAN REVIEW REQUIRED"),
}
CROPS_PER_ROW = 4


def _icon(status: str | None) -> str:
    return _ICONS.get(status or "", "•")


def _png(b64: str) -> bytes:
    return base64.b64decode(b64)


def _rules(rules: list[dict]) -> None:
    for rule in rules:
        found = f"  \n`{rule['found']}`" if rule.get("found") else ""
        st.markdown(
            f"{_icon(rule['status'])} **{rule['rule_name']}** — "
            f"{rule['status'].upper()}: {rule['message']}{found}"
        )


def _document(title: str, result: dict) -> None:
    st.subheader(title)
    for note in result["notes"]:
        st.info(note)

    if verification := result["verification"]:
        st.markdown(
            f"**Verification:** {_icon(verification['status'])} "
            f"{verification['status'].upper()}"
        )
        _rules(verification["rules"])

    if result["fields"]:
        st.markdown("**Extracted fields**")
        st.dataframe(
            [
                {
                    "Field": f["label"],
                    "Value": f["value"] if f["value"] is not None else "— not read —",
                    "Also listed": ", ".join(f["additional"]),
                    "Confidence": f["confidence"],
                    "From": f["source"],
                    "OCR text": f["raw_text"],
                }
                for f in result["fields"]
            ],
            hide_index=True,
            use_container_width=True,
        )

    for key, caption in (("boxes", "Red-line boxes"), ("rectified", "Rectified image")):
        if key in result["images"]:
            st.image(
                _png(result["images"][key]), caption=caption, use_container_width=True
            )

    if result["crops"]:
        with st.expander(f"Crops ({len(result['crops'])})"):
            for start in range(0, len(result["crops"]), CROPS_PER_ROW):
                columns = st.columns(CROPS_PER_ROW)
                for column, crop in zip(  # noqa: B905 - the last row may be short
                    columns, result["crops"][start : start + CROPS_PER_ROW]
                ):
                    column.image(_png(crop["image"]), caption=crop["label"])

    if result["ocr_text"]:
        with st.expander("Raw OCR text"):
            st.dataframe(result["ocr_text"], hide_index=True, use_container_width=True)


def render_results(result: dict) -> None:
    status = result.get("status")
    if status in _BANNERS:
        show, text = _BANNERS[status]
        show(f"### {text}")
    else:
        st.info("Nothing was verified; showing the requested outputs.")

    if cross := result.get("cross"):
        st.subheader("Cross-verification")
        _rules(cross["checks"])

    columns = [
        (title, result[key])
        for key, title in (
            ("id_card", "ID card"),
            ("land_certificate", "Land certificate"),
        )
        if result.get(key)
    ]
    for column, (title, document) in zip(
        st.columns(len(columns) or 1), columns, strict=True
    ):
        with column:
            _document(title, document)
