# MedArchive Pro

Uzaktan konsültasyon için web tabanlı hasta görüntü yönetim sistemi. Hastanın gönderdiği indirme bağlantısındaki dosyaları indirir, DICOM görüntüsü ve PDF raporu olarak ayrıştırır; hekimin görüntüleri RadiAnt ile açmasını, görüş raporu yazmasını ve diğer hekimlerle not paylaşmasını sağlar.

> Bu depo bir öğrenci projesidir. Gerçek hasta verisiyle veya klinik ortamda kullanılmadan önce güvenlik, mevzuat, yedekleme ve klinik doğrulama gereksinimleri ayrıca karşılanmalıdır.

## Özellikler
- JWT ile giriş; yönetici, hekim ve salt okunur görüntüleyici rolleri
- Hasta kaydı, arama ve süzme
- WeTransfer, Google Drive, Dropbox, OneDrive veya doğrudan bağlantıdan indirme; ZIP, TAR, 7z ve RAR açma
- Dosya imzasına göre DICOM/PDF ayrımı, PDF metnine göre laboratuvar/radyoloji ayrımı
- RadiAnt DICOM görüntüleyicisini tarayıcıdan açma (Windows)
- Şablonlu görüş raporu ve PDF çıktısı, hekimler arası notlar, istatistikler

## Kullanılan teknolojiler ve kütüphaneler
| Katman | Teknoloji |
|---|---|
| Arayüz | React 18, Vite, React Router, Axios, Zustand |
| Arka uç | Python 3.12, FastAPI, Pydantic, SQLAlchemy |
| Veritabanı | PostgreSQL 16 |
| Güvenlik | python-jose (JWT), passlib/bcrypt |
| Dosya işleme | pypdf, reportlab, py7zr, unar, Playwright, yt-dlp |
| Dağıtım | Docker Compose, Nginx |
| Test | PyTest, pytest-cov, Playwright |

Sürümler: `backend/requirements.txt`, `backend/requirements-dev.txt`, `frontend/package.json`.

## Kurulum ve çalıştırma
Gereken: Docker Desktop.

1. `.env.example` dosyasını `.env` adıyla kopyalayın ve üç değeri doldurun. `SECRET_KEY` en az 32 karakterlik rastgele bir metin olmalıdır. `POSTGRES_PASSWORD` içinde `@ : / #` kullanmayın.
2. Servisleri başlatın:
   ```
   docker compose up -d --build
   ```
3. Tarayıcıda `http://localhost` adresini açın. Kullanıcı adı `admin`, parola `.env` içindeki `ADMIN_INITIAL_PASSWORD` değeridir.
4. RadiAnt köprüsü için Windows'ta RadiAnt ve Python kuruluyken `DICOM_handler_kur.bat` dosyasını bir kez çalıştırın.

API belgeleri: `http://localhost/api/docs`. Ayrıntılı Windows kurulumu: `KURULUM_KILAVUZU.md`.

## Testler
Birim ve entegrasyon testleri Docker gerektirmez; geçici bir SQLite veritabanı kullanır. Python 3.12 ile:

```
cd backend
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
python -m pytest --cov=app --cov-branch
```

Linux/macOS'ta ilk iki komut `python3.12 -m venv .venv` ve `source .venv/bin/activate` olur. PostgreSQL ile çalıştırmak için `TEST_DATABASE_URL` verin (içindeki tablolar silinir, ayrı bir veritabanı kullanın).

Sistem testi çalışan uygulamayı Google Chrome ile dener ve örnek bir hasta kaydı oluşturur (PowerShell):

```
$env:MEDARCHIVE_URL="http://localhost"
$env:MEDARCHIVE_ADMIN_PASSWORD="<yönetici parolası>"
python -m pytest tests_sistem
```

Son sonuç: 42 birim/entegrasyon testi ve 1 sistem testi başarılı, dal dâhil kod kapsamı %64. Çıktılar: `docs/ornek_ciktilar/`.

## Örnek çıktılar
| Dosyalar | Raporlar |
|---|---|
| ![Dosyalar](docs/ornek_ciktilar/web_dosyalar.png) | ![Raporlar](docs/ornek_ciktilar/web_raporlar.png) |

PDF çıktısı: [ornek_gorus_raporu.pdf](docs/ornek_ciktilar/ornek_gorus_raporu.pdf)

## Proje yapısı
```
backend/app/          FastAPI uygulaması (core, models, schemas, routers, services)
backend/tests/        Birim ve entegrasyon testleri
backend/tests_sistem/ Tarayıcıyla sistem testi
frontend/src/         React arayüzü
nginx/                Ters vekil yapılandırması
docs/ornek_ciktilar/  Ekran görüntüleri ve test çıktıları
docker-compose.yml    Servis tanımları
aktar.py              Masaüstü sürümündeki kayıtları web sürümüne aktarır
```
