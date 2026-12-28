"""Sistem testi: çalışan uygulama gerçek bir tarayıcıyla uçtan uca denenir.

Çalıştırma (uygulama ayaktayken):
    MEDARCHIVE_URL=http://localhost MEDARCHIVE_ADMIN_PASSWORD=... pytest tests_sistem
Bilgisayarda Google Chrome kurulu olmalıdır.
"""
import functools
import http.server
import os
import re
import threading
import zipfile

import pytest
from playwright.sync_api import expect, sync_playwright
from reportlab.pdfgen import canvas

URL = os.environ.get("MEDARCHIVE_URL")
PAROLA = os.environ.get("MEDARCHIVE_ADMIN_PASSWORD", "")
# Uygulama Docker içindeyse test bilgisayarına bu adla ulaşır
SUNUCU = os.environ.get("TEST_DOSYA_SUNUCUSU", "host.docker.internal")
EKRAN = os.environ.get("EKRAN_KLASORU")
pytestmark = pytest.mark.skipif(not URL, reason="MEDARCHIVE_URL tanımlı değil")
DICOM = b"\0" * 128 + b"DICM" + b"\0" * 64


@pytest.fixture
def baglanti(tmp_path):
    with zipfile.ZipFile(tmp_path / "tetkik.zip", "w") as z:
        for ad in ("tarama_001.dcm", "seri_02", "goruntu.bin"):
            z.writestr(ad, DICOM)
        for ad, metin in (("sonuc1.pdf", "Laboratuvar Hemoglobin Glukoz"),
                          ("rapor_a.pdf", "Radyoloji Bulgular Tomografi"),
                          ("belirsiz.pdf", "Bilgilendirme formu")):
            c = canvas.Canvas(str(tmp_path / ad))
            c.drawString(72, 720, metin)
            c.save()
            z.write(tmp_path / ad, ad)
        z.writestr("notlar.txt", "not")

    class Sessiz(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("0.0.0.0", 0), functools.partial(Sessiz, directory=str(tmp_path)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://{SUNUCU}:{srv.server_port}/tetkik.zip"
    srv.shutdown()


@pytest.fixture
def sayfa():
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome", args=["--no-sandbox"])
        s = b.new_page(viewport={"width": 1100, "height": 720}, device_scale_factor=2, accept_downloads=True)
        s.on("dialog", lambda d: d.accept())
        yield s
        b.close()


def cek(s, ad):
    if EKRAN:
        s.wait_for_timeout(4500)  # bildirim kutuları kaybolsun
        s.screenshot(path=os.path.join(EKRAN, ad + ".png"))


def test_kayittan_pdf_rapora_is_akisi(sayfa, baglanti, tmp_path):
    s = sayfa
    s.goto(URL)
    s.locator("input").nth(0).fill("admin")
    s.locator("input[type=password]").fill("yanlis-parola")
    s.locator("button[type=submit]").click()
    s.wait_for_timeout(800)
    assert s.url.endswith("/login")                                   # 1. hatalı giriş

    s.locator("input").nth(0).fill("admin")
    s.locator("input[type=password]").fill(PAROLA)
    s.locator("button[type=submit]").click()
    expect(s).not_to_have_url(re.compile("login"))                    # 2. doğru giriş

    s.goto(URL + "/patients/new")
    form = s.locator("form")
    form.locator("input").nth(0).fill("Örnek")
    form.locator("input").nth(1).fill("Hasta")
    form.locator("textarea").nth(0).fill(baglanti)
    cek(s, "web_yeni_hasta")
    form.locator("button[type=submit]").click()
    s.wait_for_url(re.compile(r"/patients/\d+$"))                      # 3. kayıt + indirme
    s.wait_for_timeout(2500)
    s.reload()
    expect(s.get_by_text("Tamamlandı").first).to_be_visible()

    s.get_by_role("button", name="📁 Dosyalar").click()
    expect(s.get_by_text(re.compile("3 DICOM"))).to_be_visible()       # 4. içerikten tanıma
    cek(s, "web_dosyalar")
    s.get_by_role("button", name="📄 Raporlar").click()
    expect(s.get_by_text(re.compile("Laboratuvar"))).to_be_visible()   # 5. PDF türü
    expect(s.get_by_text(re.compile("Radyoloji"))).to_be_visible()
    cek(s, "web_raporlar")

    s.get_by_role("button", name="📝 Görüş").click()
    s.locator("textarea").fill("Bulgular: Örnek metindir.\n\nSonuç: Kontrol önerilir.")
    with s.expect_download() as d:                                     # 6. PDF çıktısı
        s.get_by_role("button", name="PDF Olarak Al").click()
    hedef = tmp_path / "rapor.pdf"
    d.value.save_as(hedef)
    assert hedef.read_bytes()[:4] == b"%PDF"
    if EKRAN:
        d.value.save_as(os.path.join(EKRAN, "ornek_gorus_raporu.pdf"))
    cek(s, "web_gorus")

    s.get_by_role("button", name="💬 Notlar").click()
    s.locator("textarea").fill("Konsültasyon notu")
    s.keyboard.press("Control+Enter")
    expect(s.locator(".card p", has_text="Konsültasyon notu")).to_be_visible()  # 7. not
    s.goto(URL + "/stats")
    s.wait_for_timeout(500)
    cek(s, "web_istatistik")
