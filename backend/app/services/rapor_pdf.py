"""Görüş raporunu Türkçe karakter destekli PDF belgesine dönüştürür."""
import io
import os
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

_ADAYLAR = [
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
]


def _yazi_tipi():
    for normal, kalin in _ADAYLAR:
        if os.path.exists(normal) and os.path.exists(kalin):
            pdfmetrics.registerFont(TTFont("Rapor", normal))
            pdfmetrics.registerFont(TTFont("Rapor-Kalin", kalin))
            return "Rapor", "Rapor-Kalin"
    raise RuntimeError("Türkçe karakter destekli yazı tipi bulunamadı")


def rapor_pdf(hasta) -> bytes:
    normal, kalin = _yazi_tipi()
    baslik = ParagraphStyle("b", fontName=kalin, fontSize=16, leading=22, spaceAfter=10)
    metin = ParagraphStyle("m", fontName=normal, fontSize=10.5, leading=16)
    satirlar = [
        ("Hasta", f"{hasta.name} {hasta.surname}"),
        ("Doğum tarihi", hasta.birth_date),
        ("Tetkik", " / ".join(x for x in (hasta.study_type, hasta.study_body, hasta.study_date) if x)),
        ("Rapor tarihi", hasta.report_date.strftime("%d.%m.%Y") if hasta.report_date else None),
    ]
    icerik = [Paragraph("Görüş Raporu", baslik)]
    icerik += [Paragraph(f'<font name="{kalin}">{k}:</font> {escape(v)}', metin) for k, v in satirlar if v]
    icerik.append(Spacer(1, 14))
    icerik += [Paragraph(escape(s) or "&nbsp;", metin) for s in (hasta.report or "").split("\n")]
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=57, rightMargin=57, topMargin=57, bottomMargin=57,
                      title="Görüş Raporu", author="MedArchive").build(icerik)
    return buf.getvalue()
