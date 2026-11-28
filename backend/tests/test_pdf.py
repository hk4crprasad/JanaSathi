import io
import re

from pypdf import PdfReader

from tests.test_api import new_session, turn


def finalize_demo(client) -> dict:
    """Run the scripted Odia demo through the API and return the FINAL complaint."""
    sid = new_session(client)
    turn(client, sid, text="")
    for _ in range(8):
        out = turn(client, sid, sample="or")
        if out["state"] == "FINAL":
            return out["complaint"]
    raise AssertionError("demo did not reach FINAL")


def test_pdf_download_is_a_real_odia_pdf(client):
    c = finalize_demo(client)
    for method in (client.get, client.post):  # CLAUDE.md says POST, PROMPTS.md says GET
        r = method(c["pdf_url"])
        assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
        assert r.headers["content-disposition"] == f'attachment; filename="janasathi-complaint-{c["id"][:8]}.pdf"'
        assert r.content.startswith(b"%PDF")

    reader = PdfReader(io.BytesIO(r.content))
    fonts = {
        str(f.get_object()["/BaseFont"])
        for page in reader.pages
        for f in page["/Resources"]["/Font"].values()
    }
    assert any("Oriya" in name for name in fonts), fonts  # bundled Noto Sans Oriya is embedded, not a fallback
    text = " ".join(page.extract_text() for page in reader.pages)
    assert "not yet submitted" in text
    assert "submitted" not in text.replace("not yet submitted", "")  # the footer is the only place it appears
    assert "Kendupali" in text and "Bargarh" in text and "pgportal.gov.in" in text
    assert not re.search(r"tracking|reference number", text, re.I)


def test_pdf_for_unknown_complaint_is_404(client):
    assert client.get("/api/complaint/does-not-exist/pdf").status_code == 404
