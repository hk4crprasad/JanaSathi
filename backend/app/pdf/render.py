"""Complaint PDF via WeasyPrint (Pango/HarfBuzz shape Odia correctly). Fonts are bundled in app/pdf/fonts."""
from datetime import datetime, timedelta, timezone
from html import escape as e
from pathlib import Path

from weasyprint import HTML

from app import routes
from app.db import Complaint
from app.flow import text as T

FONTS = Path(__file__).parent / "fonts"
IST = timezone(timedelta(hours=5, minutes=30))  # no DST, so no tzdata needed in the slim image


def _font_face(family: str, file: str, weight: int) -> str:
    return (f"@font-face {{ font-family: '{family}'; font-weight: {weight}; "
            f"src: url('{(FONTS / file).resolve().as_uri()}'); }}")


CSS = "\n".join([
    _font_face("Noto Sans", "NotoSans-Regular.ttf", 400),
    _font_face("Noto Sans", "NotoSans-Bold.ttf", 700),
    _font_face("Noto Sans Oriya", "NotoSansOriya-Regular.ttf", 400),
    _font_face("Noto Sans Oriya", "NotoSansOriya-Bold.ttf", 700),
]) + """
@page {
  size: A4; margin: 18mm 18mm 26mm 18mm;
  @bottom-center {
    content: "Prepared with JanaSathi AI \\2014  not yet submitted\\A JanaSathi AI ଦ୍ୱାରା ପ୍ରସ୍ତୁତ \\2014  ଏପର୍ଯ୍ୟନ୍ତ ଦାଖଲ ହୋଇନାହିଁ";
    white-space: pre; text-align: center; font: 10pt/1.5 'Noto Sans', 'Noto Sans Oriya'; color: #444;
  }
}
body { font: 12.5pt/1.55 'Noto Sans', 'Noto Sans Oriya', sans-serif; color: #111; }
.or { font-family: 'Noto Sans Oriya', 'Noto Sans', sans-serif; }
h1 { font-size: 22pt; margin: 0 0 4mm; }
h2 { font-size: 15pt; margin: 8mm 0 3mm; border-bottom: 1.5px solid #888; padding-bottom: 1mm; }
table { border-collapse: collapse; width: 100%; }
td { padding: 1.5mm 3mm 1.5mm 0; vertical-align: top; }
td.k { width: 38mm; font-weight: 700; }
.letter { white-space: pre-wrap; border: 1px solid #999; padding: 5mm; page-break-inside: avoid; }
.route { margin: 0 0 3mm; font-size: 11pt; line-height: 1.45; page-break-inside: avoid; }
.route b, .route .u { display: block; }
.u { color: #1a4f9c; word-break: break-all; font-size: 10pt; }
"""


def _ist_date(dt: datetime | None) -> str:
    dt = dt or datetime.now(timezone.utc)
    if dt.tzinfo is None:  # SQLite hands back naive datetimes; they were stored as UTC
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(IST).strftime("%d %b %Y")


def _details(c: Complaint) -> list[tuple[str, str]]:
    f = c.fields or {}
    rows = [
        ("Date", _ist_date(c.created_at)),
        ("Category", T.cat_name(c.category or "other", "en")),
        ("Location", ", ".join([f.get("village", ""), f.get("block", ""), f.get("district", ""), "Odisha"])),
        ("Duration", T.fmt_duration(f.get("duration", ""), "en")),
        ("Landmark", f.get("landmark")),
        ("People affected", f.get("people_affected")),
        ("Name", f.get("name")),
        ("Phone", f.get("phone")),
    ]
    return [(k, str(v)) for k, v in rows if v]


def complaint_pdf(c: Complaint) -> bytes:
    rows = "".join(f"<tr><td class=k>{e(k)}</td><td>{e(v)}</td></tr>" for k, v in _details(c))
    where = "".join(
        f"<div class=route><b>{e(r['name'])}</b><span class=u>{e(r['url'])}</span>"
        f"{e(r['how'])}<br><span class=or>{e(r['how_or'])}</span></div>"
        for r in routes.routes_for(c.category)
    )
    doc = f"""<!doctype html><html lang=en><head><meta charset=utf-8>
<title>JanaSathi AI – Complaint draft</title><style>{CSS}</style></head><body>
<h1>JanaSathi AI – Complaint draft</h1>
<table>{rows}</table>
<h2 class=or>ଅଭିଯୋଗ ପତ୍ର (Odia)</h2><div class="letter or">{e(c.text_or)}</div>
<h2>Complaint letter (English)</h2><div class=letter>{e(c.text_en)}</div>
<h2>Where to submit / <span class=or>କେଉଁଠି ଜଣାଇବେ</span></h2>{where}
</body></html>"""
    return HTML(string=doc).write_pdf()
