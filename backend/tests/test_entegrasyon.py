"""Entegrasyon testleri (kara kutu): API, veritabanı ve dosya alanı birlikte."""
import io
import os

import pytest

from app.core.config import settings


# TS1
def test_dogru_parolayla_giris(client, admin):
    assert client.get("/api/auth/me", headers=admin).json()["role"] == "admin"


@pytest.mark.parametrize("k, p", [("admin", "yanlis"), ("yok", "Test-Parola-1"), ("", "")])
def test_hatali_giris_reddedilir(client, k, p):
    assert client.post("/api/auth/login", json={"username": k, "password": p}).status_code == 401


# TS2
@pytest.mark.parametrize("yol", ["/api/patients", "/api/patients/1", "/api/patients/1/files",
                                 "/api/users", "/api/stats", "/api/templates"])
def test_tokensiz_erisim_reddedilir(client, yol):
    assert client.get(yol).status_code == 401


# TS3
def test_hekim_kullanici_yonetemez(client, kullanici):
    _, h = kullanici("hekim1")
    assert client.get("/api/users", headers=h).status_code == 403
    assert client.post("/api/users", headers=h, json={
        "username": "x", "full_name": "x", "password": "x"}).status_code == 403


# TS4
def test_hasta_kaydi_ve_arama(client, admin, hasta):
    hasta("Ayşe", "Örnek", country="Almanya")
    hasta("Mehmet", "Deneme")
    r = client.get("/api/patients", params={"q": "Örnek"}, headers=admin).json()
    assert r["total"] == 1 and r["items"][0]["name"] == "Ayşe"


def test_soyadsiz_hasta_reddedilir(client, admin):
    assert client.post("/api/patients", json={"name": "Ali"}, headers=admin).status_code == 422


# TS5
def test_baglantidan_indirme_ve_ayristirma(client, admin, hasta, dosya_sunucusu):
    link = dosya_sunucusu + "/tetkik.zip"
    p = hasta(links=[link])
    assert p["status"] == "Bekliyor"
    client.post("/api/download/start", json={"patient_id": p["id"], "links": [link]}, headers=admin)
    d = client.get(f"/api/patients/{p['id']}/files", headers=admin).json()
    assert d["count"] == 7
    assert {f["name"] for f in d["files"] if f["is_pdf"]} == {"sonuc1.pdf", "rapor_a.pdf", "belirsiz.pdf"}
    assert client.get(f"/api/patients/{p['id']}", headers=admin).json()["status"] == "Tamamlandı"


# TS6
def test_uzantisiz_dicom_taninir(client, admin, hasta, dosya_sunucusu):
    p = hasta()
    client.post("/api/download/start", headers=admin,
                json={"patient_id": p["id"], "links": [dosya_sunucusu + "/tetkik.zip"]})
    d = client.get(f"/api/patients/{p['id']}/files", headers=admin).json()
    assert {f["name"] for f in d["files"] if f["is_dicom"]} == {"tarama_001.dcm", "seri_02", "goruntu.bin"}


# TS7
def test_basarisiz_indirme_tamamlandi_sayilmaz(client, admin, hasta, dosya_sunucusu):
    link = dosya_sunucusu + "/yok.zip"
    p = hasta(links=[link])
    client.post("/api/download/start", json={"patient_id": p["id"], "links": [link]}, headers=admin)
    assert client.get(f"/api/patients/{p['id']}", headers=admin).json()["status"] == "Hata"


# TS8
def test_hasta_dosyasi_girissiz_acilamaz(client, admin, hasta):
    p = hasta()
    client.post(f"/api/files/upload/{p['id']}", headers=admin,
                files={"file": ("rapor.pdf", io.BytesIO(b"%PDF-1.4 gizli"))})
    klasor = os.path.basename(p["files_dir"])
    assert os.path.exists(os.path.join(settings.FILES_DIR, klasor, "rapor.pdf"))
    assert client.get(f"/files/{klasor}/rapor.pdf").status_code in (401, 404)


# TS9
def test_klasor_disina_cikilamaz(client, admin, hasta):
    p = hasta()
    r = client.get(f"/api/patients/{p['id']}/files/open",
                   params={"path": "../../../../etc/passwd"}, headers=admin)
    assert r.status_code == 400


# TS10
def test_iki_hekim_ayni_kayda_not_ekler(client, kullanici, hasta):
    _, h1 = kullanici("radyolog", email="r@ornek.com")
    _, h2 = kullanici("onkolog", email="o@ornek.com")
    p = hasta(baslik=h1)
    for h, m in ((h1, "Birinci görüş"), (h2, "İkinci görüş")):
        assert client.post(f"/api/patients/{p['id']}/comments", json={"text": m}, headers=h).status_code == 200
    notlar = client.get(f"/api/patients/{p['id']}/comments", headers=h2).json()
    assert [(n["username"], n["text"]) for n in notlar] == [
        ("Radyolog", "Birinci görüş"), ("Onkolog", "İkinci görüş")]


# TS11
def test_epostasiz_iki_kullanici_eklenebilir(client, admin):
    for ad in ("bir", "iki"):
        r = client.post("/api/users", headers=admin, json={
            "username": ad, "full_name": ad, "password": "Gizli-123", "email": ""})
        assert r.status_code == 200


# TS12
def test_kaydi_olan_kullanici_silinince_sunucu_hatasi_olmaz(client, admin, kullanici, hasta):
    uid, h = kullanici("hekim2")
    hasta(baslik=h)
    assert client.delete(f"/api/users/{uid}", headers=admin).status_code == 409
    uid, _ = kullanici("hekim3")
    assert client.delete(f"/api/users/{uid}", headers=admin).status_code == 200


# TS13
def test_goruntuleyici_rolu_kayit_degistiremez(client, admin, kullanici, hasta):
    _, v = kullanici("izleyici", "viewer")
    p = hasta()
    assert client.get(f"/api/patients/{p['id']}", headers=v).status_code == 200
    assert client.post("/api/patients", json={"name": "a", "surname": "b"}, headers=v).status_code == 403
    assert client.put(f"/api/patients/{p['id']}/report", json={"report": "x"}, headers=v).status_code == 403


# TS14
def test_gorus_raporu_pdf_olarak_alinir(client, admin, hasta):
    from pypdf import PdfReader
    p = hasta("Işıl", "Şahingöz")
    client.put(f"/api/patients/{p['id']}/report", json={"report": "Sonuç: ek görüntüleme önerilir."}, headers=admin)
    r = client.get(f"/api/patients/{p['id']}/report/pdf", headers=admin)
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    metin = "".join(s.extract_text() for s in PdfReader(io.BytesIO(r.content)).pages)
    assert "Işıl Şahingöz" in metin and "ek görüntüleme önerilir" in metin


def test_istatistikler(client, admin, hasta):
    hasta(links=["https://ornek.com/a.zip"], study_type="MRI")
    hasta(study_type="CT")
    s = client.get("/api/stats", headers=admin).json()
    assert (s["total_patients"], s["pending"]) == (2, 1)
