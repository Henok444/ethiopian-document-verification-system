from pathlib import Path

import pytest

from src.extraction.schemas import ExtractedDocument
from src.extraction_for_land_certificate_document.field_finder import FoundField
from src.verification.schemas import VerificationStatus
from src.verification_for_land_certificate_document import engine, woredas
from src.verification_for_land_certificate_document.woredas import (
    load_woredas,
    match_woreda,
    transliterate,
)

# A small hand-made sample for tests only, not the real woreda list.
SAMPLE_CSV = """woreda,zone,region
Fogera,South Gondar,Amhara
Libo Kemkem,South Gondar,Amhara
Lume,East Shewa,Oromia
Shashemene,West Arsi,Oromia
Sinana,Bale,Oromia
Amaro,Amaro,SNNP
"""


@pytest.fixture
def sample_list(tmp_path, monkeypatch) -> Path:
    path = tmp_path / "woredas.csv"
    path.write_text(SAMPLE_CSV, encoding="utf-8")
    monkeypatch.setattr(woredas, "WOREDA_LIST", path)
    return path


@pytest.mark.parametrize(
    ("geez", "latin"),
    [("ፎገራ", "fogera"), ("ሊቦ ከምከም", "libo kemkem"), ("አማራ", "amara")],
)
def test_transliterate(geez, latin):
    assert transliterate(geez) == latin


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("ፎገራ", "Fogera"),  # Ge'ez, transliterated
        ("ሊቦ ከምከም", "Libo Kemkem"),
        ("Lumee", "Lume"),  # Oromo doubled vowel
        ("Shaashamannee", "Shashemene"),  # Oromo spelling, different vowels
        ("Fogara", "Fogera"),  # one misread vowel
        ("Sinana", "Sinana"),
    ],
)
def test_known_woredas_match(sample_list, value, expected):
    match = match_woreda(value, load_woredas(sample_list))
    assert match is not None
    assert match[0].name == expected


@pytest.mark.parametrize("value", ["Han", "አማራ", "Lemu", "xyz123"])
def test_unknown_values_do_not_match(sample_list, value):
    assert match_woreda(value, load_woredas(sample_list)) is None


def test_missing_list_file_loads_nothing(tmp_path):
    assert load_woredas(tmp_path / "missing.csv") == ()


def land_doc(woreda, confidence=0.95):
    return ExtractedDocument(
        "land_certificate",
        raw_fields={"woreda": FoundField("woreda", woreda, confidence, 100.0, 0)},
    )


def location_rule(doc):
    return engine._location_rule(doc, min_confidence=0.80)


def test_known_woreda_passes_with_canonical_name(sample_list):
    rule = location_rule(land_doc("ፎገራ"))
    assert rule.status == VerificationStatus.PASSED
    assert "Fogera, South Gondar, Amhara" in rule.found_value


def test_unknown_woreda_needs_review(sample_list):
    rule = location_rule(land_doc("Han"))
    assert rule.status == VerificationStatus.NEEDS_REVIEW
    assert "not a known woreda" in rule.message


def test_low_confidence_still_needs_review_for_a_known_woreda(sample_list):
    rule = location_rule(land_doc("Lumee", confidence=0.5))
    assert rule.status == VerificationStatus.NEEDS_REVIEW
    assert "confidence" in rule.message


def test_without_a_list_any_woreda_passes(tmp_path, monkeypatch):
    monkeypatch.setattr(woredas, "WOREDA_LIST", tmp_path / "missing.csv")
    assert location_rule(land_doc("Han")).status == VerificationStatus.PASSED
