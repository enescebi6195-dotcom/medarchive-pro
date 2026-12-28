"""Dosyaları uzantıya bakmadan, içerik imzasına göre sınıflandırır.

DICOM: 128 baytlık önsözden sonra gelen "DICM" imzası
PDF  : dosya başındaki "%PDF" imzası; metindeki anahtar kelimelere göre
       laboratuvar / radyoloji ayrımı yapılır.
İmza bulunamazsa eski davranış korunur ve uzantıya bakılır.
"""
import logging
import os
from functools import lru_cache
from typing import Optional, Tuple

logging.getLogger("pypdf").setLevel(logging.ERROR)

DICOM_UZANTILARI = (".dcm", ".dicom", ".ima", ".dcm30")
LAB = ("laboratuvar", "hemoglobin", "glukoz", "kreatinin", "lokosit", "biyokimya", "hemogram")
RAD = ("radyoloji", "bulgular", "tomografi", "manyetik", "mri", "ultrason", "rontgen")
BILINMIYOR = "Sınıflandırılamadı"
_TR = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def _pdf_kategorisi(yol: str) -> str:
    from pypdf import PdfReader
    try:
        sayfalar = PdfReader(yol).pages
        metin = " ".join((s.extract_text() or "") for s in sayfalar).translate(_TR).lower()
    except Exception:
        return BILINMIYOR
    lab = sum(k in metin for k in LAB)
    rad = sum(k in metin for k in RAD)
    if lab > rad:
        return "Laboratuvar"
    if rad > lab:
        return "Radyoloji"
    return BILINMIYOR


@lru_cache(maxsize=4096)
def _siniflandir(yol: str, _boyut: int, _mtime: int) -> Tuple[str, Optional[str]]:
    with open(yol, "rb") as f:
        bas = f.read(132)
    ad = yol.lower()
    if bas[128:132] == b"DICM":
        return "dicom", None
    if bas[:4] == b"%PDF":
        return "pdf", _pdf_kategorisi(yol)
    if ad.endswith(DICOM_UZANTILARI):
        return "dicom", None
    if ad.endswith(".pdf"):
        return "pdf", BILINMIYOR
    return "diger", None


def siniflandir(yol: str) -> Tuple[str, Optional[str]]:
    """(tür, PDF kategorisi) döndürür; tür: dicom, pdf veya diger."""
    try:
        st = os.stat(yol)
        return _siniflandir(yol, st.st_size, st.st_mtime_ns)
    except OSError:
        return "diger", None
