"""Birim testleri (beyaz kutu): tek işlevler, veritabanı ve ağ olmadan."""
import io
import tarfile
from datetime import timedelta

import pytest
from jose import ExpiredSignatureError, jwt

from app.core import security
from app.core.config import settings
from app.routers import download


def test_parola_ozetlenir_ve_dogrulanir():
    ozet = security.hash_password("Gizli-123")
    assert "Gizli-123" not in ozet and ozet.startswith("$2")
    assert security.verify_password("Gizli-123", ozet)
    assert not security.verify_password("gizli-123", ozet)


def test_suresi_dolan_token_reddedilir():
    t = security.create_access_token({"sub": "a"}, timedelta(seconds=-1))
    with pytest.raises(ExpiredSignatureError):
        jwt.decode(t, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])


@pytest.mark.parametrize("girdi, beklenen", [
    ("https://drive.google.com/file/d/ABC_12-3/view", "__gdrive__ABC_12-3"),
    ("https://drive.google.com/open?id=XYZ9", "__gdrive__XYZ9"),
    ("https://we.tl/t-abc", "__wetransfer__https://we.tl/t-abc"),
    ("https://www.dropbox.com/s/k/a.zip?dl=0", "https://dl.dropboxusercontent.com/s/k/a.zip?dl=1"),
    ("https://ornek.com/a.zip", "https://ornek.com/a.zip"),
    ("ftp://ornek.com/a.zip", None),
])
def test_baglanti_cozumleme(girdi, beklenen):
    assert download._resolve_link(girdi) == beklenen


def test_tar_arsivi_hedef_klasor_disina_yazamaz(tmp_path):
    hedef = tmp_path / "hasta"
    hedef.mkdir()
    arsiv = hedef / "kotu.tar"
    with tarfile.open(arsiv, "w") as t:
        bilgi = tarfile.TarInfo("../kacak.txt")
        bilgi.size = 1
        t.addfile(bilgi, io.BytesIO(b"x"))
    download._extract(str(arsiv), str(hedef), lambda m: None)
    assert not (tmp_path / "kacak.txt").exists()
