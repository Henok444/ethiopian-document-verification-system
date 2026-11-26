from src.verification.name_matcher import match_names
from src.verification.schemas import VerificationStatus


def test_match_names_exact_latin_qubee():
    res = match_names("Caalaa Guddataa Tolasaa", "Caalaa Guddataa Tolasaa")
    assert res.status == VerificationStatus.PASSED
    assert "100.0%" in res.message


def test_match_names_exact_amharic():
    res = match_names("አበበ ከበደ ተሰማ", "አበበ ከበደ ተሰማ")
    assert res.status == VerificationStatus.PASSED
    assert "100.0%" in res.message


def test_match_names_ethiopic_phonetic_variations():
    # ሠይፉ vs ሰይፉ (ሠ and ሰ are phonetically identical in modern Amharic)
    res = match_names("አበበ ሠይፉ ተሰማ", "አበበ ሰይፉ ተሰማ")
    assert res.status == VerificationStatus.PASSED
    assert "100.0%" in res.message


def test_match_names_title_stripping():
    # "አቶ ማህሌት ንጉሴ" vs "ማህሌት ንጉሴ"
    res = match_names("አቶ ማህሌት ንጉሴ በቀለ", "ማህሌት ንጉሴ በቀለ")
    assert res.status == VerificationStatus.PASSED


def test_match_names_slight_ocr_noise():
    # 1 character typo from OCR
    res = match_names("Abebe Kebede Tesema", "Abcbe Kebede Tesema")
    assert res.status == VerificationStatus.PASSED


def test_match_names_complete_mismatch_fails():
    res = match_names("Abebe Kebede Tesema", "Chala Gudata Tolasa")
    assert res.status == VerificationStatus.FAILED
    assert "mismatch" in res.message.lower()
