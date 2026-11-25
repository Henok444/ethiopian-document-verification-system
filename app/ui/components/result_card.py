import streamlit as st

_ICONS = {"passed": "✅", "failed": "❌", "needs_review": "⚠️"}


def _icon(status: str | None) -> str:
    return _ICONS.get((status or "").lower(), "•")


def _render_rule(rule: dict) -> None:
    status = (rule.get("status") or "unknown").lower()
    st.markdown(
        f"{_icon(status)} **{rule.get('rule_name', 'rule')}** — {status.upper()}  \n"
        f"{rule.get('message', '')}"
    )
    if rule.get("found") is not None:
        st.caption(f"Found: `{rule['found']}`")


def _render_document(title: str, document: dict | None) -> None:
    st.markdown(f"#### {title}")
    if document is None:
        st.info("Not checked.")
        return
    status = (document.get("status") or "unknown").lower()
    st.markdown(f"{_icon(status)} **{status.upper()}** — {document.get('summary', '')}")
    for rule in document.get("rule_results", []):
        _render_rule(rule)


def render_loan_result(result: dict) -> None:
    """Overall decision first, then the name match and each document's rules."""
    status = (result.get("status") or "unknown").lower()
    if status == "passed":
        st.success("### ✅ APPLICATION PASSED")
    elif status == "failed":
        st.error("### ❌ APPLICATION FAILED")
    elif status == "needs_review":
        st.warning("### ⚠️ HUMAN REVIEW REQUIRED")
    else:
        st.info(f"### Status: {status.upper()}")

    st.write(result.get("summary", ""))
    if result.get("woreda"):
        st.caption(f"Application woreda: {result['woreda']}")

    st.markdown("#### Borrower vs landholder")
    _render_rule(result.get("name_match", {}))

    id_col, land_col = st.columns(2)
    with id_col:
        _render_document("ID card", result.get("id_result"))
    with land_col:
        _render_document("Land certificate", result.get("land_result"))
