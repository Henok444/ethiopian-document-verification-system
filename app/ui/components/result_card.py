import streamlit as st

_ICONS = {"passed": "✅", "failed": "❌", "needs_review": "⚠️"}


def render_loan_result(result: dict) -> None:
    """The name check: decision first, then the names read from each document."""
    status = (result.get("status") or "unknown").lower()
    if status == "passed":
        st.success("### ✅ NAMES MATCH")
    elif status == "failed":
        st.error("### ❌ NAMES DO NOT MATCH")
    elif status == "needs_review":
        st.warning("### ⚠️ HUMAN REVIEW REQUIRED")
    else:
        st.info(f"### Status: {status.upper()}")

    st.write(result.get("summary", ""))

    id_col, land_col = st.columns(2)
    with id_col:
        st.markdown(f"#### ID card ({result.get('kebele', '')})")
        st.markdown(f"**{result.get('id_name') or 'Name not read'}**")
    with land_col:
        st.markdown("#### Land certificate")
        names = result.get("land_names") or []
        if names:
            for name in names:
                st.markdown(f"**{name}**")
        else:
            st.markdown("**No landholder name read**")

    match = result.get("name_match") or {}
    st.caption(
        f"{_ICONS.get((match.get('status') or '').lower(), '•')} "
        f"{match.get('message', '')}"
    )
