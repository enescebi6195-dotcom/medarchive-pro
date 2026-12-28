"""PyTest ortak ayarları.

Varsayılan olarak geçici bir SQLite veritabanı kullanılır; PostgreSQL ile
çalıştırmak için TEST_DATABASE_URL ortam değişkeni verilebilir.
"""
import functools
import http.server
import io
import os
import sys
import tempfile
import threading
import zipfile

import pytest

_TMP = tempfile.mkdtemp(prefix="medarchive_test_")
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "sqlite:///" + os.path.join(_TMP, "test.db").replace("\\", "/"))
os.environ["SECRET_KEY"] = "yalnizca-test-icin-kullanilan-gizli-anahtar"
os.environ["ADMIN_INITIAL_PASSWORD"] = "Test-Parola-1"
os.environ["FILES_DIR"] = os.path.join(_TMP, "files")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import event  # noqa: E402

from app.core.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

if engine.dialect.name == "sqlite":
    @event.listens_for(engine, "connect")
    def _yabanci_anahtar(conn, _):
        conn.execute("PRAGMA foreign_keys=ON")

DICOM = b"\0" * 128 + b"DICM" + b"\0" * 64


def pdf_uret(metin: str) -> bytes:
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 720, metin)
    c.save()
    return buf.getvalue()


@pytest.fixture
def client():
    """Her test boş bir veritabanı ve ilk yönetici hesabıyla başlar."""
    Base.metadata.drop_all(bind=engine)
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def giris(client, kullanici, parola):
    r = client.post("/api/auth/login", json={"username": kullanici, "password": parola})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


@pytest.fixture
def admin(client):
    return giris(client, "admin", "Test-Parola-1")


@pytest.fixture
def kullanici(client, admin):
    """İstenen rolde kullanıcı oluşturup (id, başlık) döndüren yardımcı."""
    def _yap(ad, rol="doctor", **ek):
        govde = {"username": ad, "full_name": ad.title(), "password": "Gizli-123", "role": rol, **ek}
        r = client.post("/api/users", json=govde, headers=admin)
        assert r.status_code == 200, r.text
        return r.json()["id"], giris(client, ad, "Gizli-123")
    return _yap


@pytest.fixture
def hasta(client, admin):
    def _yap(ad="Deneme", soyad="Hasta", baslik=None, **ek):
        r = client.post("/api/patients", json={"name": ad, "surname": soyad, **ek},
                        headers=baslik or admin)
        assert r.status_code == 200, r.text
        return r.json()
    return _yap


@pytest.fixture
def dosya_sunucusu(tmp_path):
    """Hastanın gönderdiği bağlantıyı taklit eden yerel HTTP sunucusu."""
    with zipfile.ZipFile(tmp_path / "tetkik.zip", "w") as z:
        z.writestr("tarama_001.dcm", DICOM)
        z.writestr("seri_02", DICOM)
        z.writestr("goruntu.bin", DICOM)
        z.writestr("sonuc1.pdf", pdf_uret("Laboratuvar Hemoglobin 13.5 Glukoz 92"))
        z.writestr("rapor_a.pdf", pdf_uret("Radyoloji Raporu Bulgular Tomografi"))
        z.writestr("belirsiz.pdf", pdf_uret("Bilgilendirme formu"))
        z.writestr("notlar.txt", "not")

    class Sessiz(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(Sessiz, directory=str(tmp_path)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()
