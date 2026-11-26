"""
Cross-Document Name Matcher: Evaluates identity consistency between Borrower ID and Land Certificate.
Supports Ethiopian 3-part names, fuzzy character matching, and Ethiopic script normalizations.
"""

import re

from rapidfuzz import fuzz

from src.extraction.schemas import NameField
from src.verification.schemas import RuleResult, VerificationStatus

ETH_FAMILY_MAP = {
    # ሀ ሐ ኀ -> collapse to ሀ
    "ሐ": "ሀ",
    "ሑ": "ሁ",
    "ሒ": "ሂ",
    "ሓ": "ሃ",
    "ሔ": "ሄ",
    "ሕ": "ህ",
    "ሖ": "ሆ",
    "ኀ": "ሀ",
    "ኁ": "ሁ",
    "ኂ": "ሂ",
    "ኃ": "ሃ",
    "ኄ": "ሄ",
    "ኅ": "ህ",
    "ኆ": "ሆ",
    # ሰ ሠ -> collapse to ሰ
    "ሠ": "ሰ",
    "ሡ": "ሱ",
    "ሢ": "ሲ",
    "ሣ": "ሳ",
    "ሤ": "ሴ",
    "ሥ": "ስ",
    "ሦ": "ሶ",
    # አ ዐ -> collapse to አ
    "ዐ": "አ",
    "ዑ": "ኡ",
    "ዒ": "ኢ",
    "ዓ": "ኣ",
    "ዔ": "ኤ",
    "ዕ": "እ",
    "ዖ": "ኦ",
    # ጸ ፀ -> collapse to ጸ
    "ፀ": "ጸ",
    "ፁ": "ጹ",
    "ፂ": "ጺ",
    "ፃ": "ጻ",
    "ፄ": "ጼ",
    "ፅ": "ጽ",
    "ፆ": "ጾ",
}


def normalize_ethiopic_phonetics(text: str) -> str:
    """Normalizes interchangeable Ge'ez phonetic characters (e.g. ሰ/ሠ, ሀ/ሐ/ኀ, አ/ዐ)."""
    return "".join(ETH_FAMILY_MAP.get(c, c) for c in text)


def clean_name_text(text: str) -> str:
    """Removes common prefixes, punctuation, and extra whitespace."""
    # Remove titles like አቶ (Mr.), ወ/ሮ (Mrs.), Obbo, Aadde
    cleaned = re.sub(
        r"^(አቶ|ወ\s*/?\s*ሮ|ወ\s*/?\s*ሪት|obbo|aadde)\s*[:፡]?\s*",
        "",
        text,
        flags=re.IGNORECASE,
    )
    # Remove punctuation
    cleaned = re.sub(r"[:፡\.\,\/\-]", " ", cleaned)
    return " ".join(cleaned.split()).strip().lower()


def match_names(
    id_name: NameField | str,
    land_name: NameField | str,
    pass_threshold: float = 0.85,
    review_threshold: float = 0.70,
) -> RuleResult:
    """
    Compares borrower name from ID against landholder name from Land Certificate.

    Parameters
    ----------
    id_name : NameField or str
        Name extracted from Kebele ID or National ID.
    land_name : NameField or str
        Name extracted from Landholding Certificate.
    pass_threshold : float
        Minimum similarity score for automatic PASS (default 0.85).
    review_threshold : float
        Minimum similarity score for manual review routing (default 0.70).

    Returns
    -------
    RuleResult
        Detailed result including status, similarity percentage, and matched strings.
    """
    id_full = id_name.full_name if isinstance(id_name, NameField) else str(id_name)
    land_full = (
        land_name.full_name if isinstance(land_name, NameField) else str(land_name)
    )

    id_clean = clean_name_text(id_full)
    land_clean = clean_name_text(land_full)

    if not id_clean or not land_clean:
        return RuleResult(
            rule_name="cross_document_name_match",
            status=VerificationStatus.FAILED,
            message="One or both names are missing for cross-document verification",
            found_value=f"ID: '{id_full}' | Land: '{land_full}'",
        )

    # 1. Phonetic normalization for Ethiopic script
    id_norm = normalize_ethiopic_phonetics(id_clean)
    land_norm = normalize_ethiopic_phonetics(land_clean)

    # 2. Token Sort Ratio (handles word reordering or extra titles)
    token_score = fuzz.token_sort_ratio(id_norm, land_norm) / 100.0

    # 3. Direct Levenshtein Ratio
    direct_score = fuzz.ratio(id_norm, land_norm) / 100.0

    # 4. If both are structured 3-part names, compute part-by-part match
    if isinstance(id_name, NameField) and isinstance(land_name, NameField):
        first_sim = (
            fuzz.ratio(
                normalize_ethiopic_phonetics(id_name.first_name.strip().lower()),
                normalize_ethiopic_phonetics(land_name.first_name.strip().lower()),
            )
            / 100.0
        )
        father_sim = (
            fuzz.ratio(
                normalize_ethiopic_phonetics(id_name.father_name.strip().lower()),
                normalize_ethiopic_phonetics(land_name.father_name.strip().lower()),
            )
            / 100.0
        )
        grand_sim = 1.0
        if id_name.grandfather_name and land_name.grandfather_name:
            grand_sim = (
                fuzz.ratio(
                    normalize_ethiopic_phonetics(
                        id_name.grandfather_name.strip().lower()
                    ),
                    normalize_ethiopic_phonetics(
                        land_name.grandfather_name.strip().lower()
                    ),
                )
                / 100.0
            )

        # Weighted combination: Personal name (40%), Father (40%), Grandfather (20%)
        part_score = (first_sim * 0.40) + (father_sim * 0.40) + (grand_sim * 0.20)
        overall_similarity = max(token_score, direct_score, part_score)
    else:
        overall_similarity = max(token_score, direct_score)

    similarity_pct = round(overall_similarity * 100, 1)

    if overall_similarity >= pass_threshold:
        return RuleResult(
            rule_name="cross_document_name_match",
            status=VerificationStatus.PASSED,
            message=f"Borrower identity matches landholder ({similarity_pct}% similarity)",
            found_value=f"'{id_clean}' <-> '{land_clean}'",
        )
    elif overall_similarity >= review_threshold:
        return RuleResult(
            rule_name="cross_document_name_match",
            status=VerificationStatus.NEEDS_REVIEW,
            message=f"Possible name match with variations ({similarity_pct}% similarity), manual review recommended",
            found_value=f"'{id_clean}' <-> '{land_clean}'",
        )
    else:
        return RuleResult(
            rule_name="cross_document_name_match",
            status=VerificationStatus.FAILED,
            message=f"Name mismatch ({similarity_pct}% similarity): borrower is not registered landholder",
            found_value=f"'{id_clean}' <-> '{land_clean}'",
        )
