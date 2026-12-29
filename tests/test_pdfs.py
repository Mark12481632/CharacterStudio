from io import BytesIO

import pytest
from PIL import Image
from pypdf import PdfReader
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm

from studio import create_app, images


def post(client, path, **data):
    return client.post(path, data=data, headers={"X-Studio": "1"})


@pytest.fixture
def client(tmp_path, monkeypatch):
    app = create_app(tmp_path)
    app.testing = True
    client = app.test_client()

    def render(key, prompt, *args, **kwargs):
        buf = BytesIO()
        Image.new("RGB", (80, 80), prompt).save(buf, "PNG")
        return buf.getvalue()

    monkeypatch.setattr(images, "render", render)
    for color in ("red", "green", "blue"):
        assert post(client, "/generate", prompt=color).status_code == 200
    return client


def colors(pdf):
    reader = PdfReader(BytesIO(pdf))
    return [page.images[0].image.getpixel((1, 1)) for page in reader.pages]


def test_pdf_lifecycle(client, tmp_path):
    assert b"Create PDF" in client.get("/").data
    new = client.get("/pdfs/new?album=1&image=3&image=1")
    assert b'data-order="3,1"' in new.data and b'action="/pdfs/generate"' in new.data
    assert post(
        client, "/pdfs/generate", title="My book", album=1, image=[3, 1]
    ).json == {"id": 1}
    pdf = client.get("/pdfs/1")
    assert (
        pdf.mimetype == "application/pdf"
        and "inline" in pdf.headers["Content-Disposition"]
    )
    assert colors(pdf.data) == [(0, 0, 255), (255, 0, 0)]
    first = PdfReader(BytesIO(pdf.data)).pages[0]
    assert tuple(map(float, first.mediabox[2:])) == pytest.approx(A4)
    matrix = next(
        args
        for args, op in first.get_contents().operations
        if op == b"cm" and args[0] > 1
    )
    assert float(matrix[4]) == pytest.approx(15 * mm, abs=0.01)
    assert float(matrix[0]) == pytest.approx(A4[0] - 30 * mm, abs=0.01)
    assert float(matrix[5]) > 15 * mm
    assert b"My book" in client.get("/pdfs").data
    assert b'action="/pdfs/1/generate"' in client.get("/pdfs/1/edit").data
    assert (
        post(client, "/pdfs/1/generate", title="Revised", image=[1, 2]).status_code
        == 200
    )
    reopened = create_app(tmp_path).test_client()
    download = reopened.get("/pdfs/1?download=1")
    assert "attachment" in download.headers["Content-Disposition"]
    assert colors(download.data) == [(255, 0, 0), (0, 128, 0)]
    assert post(reopened, "/pdfs/1/delete").status_code == 200
    assert reopened.get("/pdfs/1").status_code == 404
    assert reopened.get("/gallery/1").status_code == 200


def test_lock_after_final_reference(client, tmp_path):
    post(client, "/galleries", action="create", name="Trip")
    post(
        client, "/galleries/images", action="copy", album=1, destination=2, image=[1, 2]
    )
    assert (
        post(client, "/pdfs/generate", title="Trip", album=2, image=[1, 3]).status_code
        == 400
    )
    assert (
        post(client, "/pdfs/generate", title="Trip", album=2, image=[1, 2]).status_code
        == 200
    )
    saved = client.get("/pdfs/1").data
    post(client, "/gallery/1/delete", album=2)
    assert client.get("/pdfs/1/edit").status_code == 200
    post(client, "/galleries", action="delete", album=2)
    assert client.get("/pdfs/1").data == saved
    assert client.get("/pdfs/1/edit").status_code == 200
    post(client, "/gallery/1/delete", album=1, permanent=1)
    client = create_app(tmp_path).test_client()
    assert client.get("/gallery/1").status_code == 404
    assert b"Read-only" in client.get("/pdfs").data
    assert client.get("/pdfs/1/edit").status_code == 409
    blocked = post(client, "/pdfs/1/generate", title="Bypass", image=[2])
    assert blocked.status_code == 400 and "cannot be edited" in blocked.json["error"]
    assert client.get("/pdfs/1?download=1").data == saved
    assert post(client, "/pdfs/1/delete").status_code == 200


def test_invalid_requests(client):
    assert client.post("/pdfs/generate").status_code == 403
    for ids in ([], [1, 1], [99]):
        assert (
            post(client, "/pdfs/generate", album=1, title="A", image=ids).status_code
            == 400
        )
    assert (
        post(client, "/pdfs/generate", album=1, title=" ", image=[1]).status_code == 400
    )
    assert (
        post(client, "/pdfs/4/generate", title="Missing", image=[1]).status_code == 400
    )
