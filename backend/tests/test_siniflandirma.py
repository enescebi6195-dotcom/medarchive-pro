"""İçeriğe dayalı ayrıştırma için birim testleri."""
import pytest

from conftest import DICOM, pdf_uret

siniflandirici = pytest.importorskip("app.services.siniflandirici")


@pytest.mark.parametrize("ad, icerik, tur, kategori", [
    ("seri_02", DICOM, "dicom", None),
    ("goruntu.bin", DICOM, "dicom", None),
    ("adsiz", pdf_uret("Hemoglobin Glukoz"), "pdf", "Laboratuvar"),
    ("r.pdf", pdf_uret("Radyoloji Bulgular"), "pdf", "Radyoloji"),
    ("b.pdf", pdf_uret("Bilgilendirme formu"), "pdf", "Sınıflandırılamadı"),
    ("bozuk.pdf", b"%PDF-bozuk", "pdf", "Sınıflandırılamadı"),
    ("n.txt", b"not", "diger", None),
    ("bos", b"", "diger", None),
    ("sahte.dcm", b"DICM", "dicom", None),   # imza yoksa uzantıya geri dönülür
])
def test_siniflandir(tmp_path, ad, icerik, tur, kategori):
    yol = tmp_path / ad
    yol.write_bytes(icerik)
    assert siniflandirici.siniflandir(str(yol)) == (tur, kategori)
