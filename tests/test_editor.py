import base64
import json
import sqlite3
from io import BytesIO
from unittest.mock import Mock

import pytest
from PIL import Image

from studio import create_app, images

HEADERS = {"X-Studio": "1"}


@pytest.mark.parametrize("side", [816, 1024])
def test_edit_roundtrip(tmp_path, monkeypatch, side):
    buf = BytesIO()
    original = Image.linear_gradient("L").resize((side, side)).convert("RGB")
    original.save(buf, "PNG")
    render = Mock(return_value=buf.getvalue())
    monkeypatch.setattr(images, "render", render)
    client = create_app(tmp_path).test_client()

    def edit(action, items=None):
        fields = {} if items is None else {"items": json.dumps(items)}
        return client.post("/gallery/1/" + action, headers=HEADERS, data=fields)

    response = client.post(
        "/generate",
        headers=HEADERS,
        data={
            "prompt": 'Street. Ann says: "Hello!" Caption: "Today" Bob thinks: "Hmm…"',
            "quality": "low" if side == 816 else "high",
        },
    )
    assert response.status_code == 200
    before = client.get("/gallery/1").data
    initial = edit("preview").json["items"]
    assert [item["label"] for item in initial] == ["Caption", "Ann says", "Bob thinks"]
    moved = [
        dict(text=item["text"], pos=[item["rect"][0], y], target=item["target"])
        for y, item in zip([940, 690, 700], initial, strict=True)
    ]
    moved[0]["text"] = "Changed"
    preview = edit("preview", moved).json
    assert client.get("/gallery/1").data == before
    assert edit("preview").json["items"] == initial
    layer = Image.open(BytesIO(base64.b64decode(preview["layer"])))
    assert layer.getpixel((256, 600))[3] > 0
    assert layer.getpixel((256, 100))[3] == 0
    assert edit("save", moved).status_code == 200
    client = create_app(tmp_path).test_client()
    assert edit("preview").json["items"] == preview["items"]
    assert client.get("/gallery/1/original").data == buf.getvalue()
    result = Image.open(BytesIO(client.get("/gallery/1").data))
    assert result.size == (side, side)
    region = (0, 0, side, side // 3)
    assert result.crop(region).tobytes() == original.crop(region).tobytes()
    moved[1]["target"] = [890, 730]
    assert edit("save", moved).status_code == 200
    latest = edit("preview").json["items"]
    assert latest[1]["target"] == [890, 730]
    assert latest[1]["rect"] == preview["items"][1]["rect"]
    moved[1]["pos"] = [-1, 700]
    assert edit("save", moved).status_code == 400
    assert edit("save", []).status_code == 400
    assert edit("preview").json["items"] == latest
    assert client.post("/gallery/1/save").status_code == 403
    assert (
        client.post(
            "/gallery/1/delete", headers=HEADERS, data={"album": 1, "permanent": 1}
        ).status_code
        == 200
    )
    assert edit("preview").status_code == 404
    assert client.get("/gallery/1/original").status_code == 404
    render.assert_called_once()


def test_legacy_and_caption_only(tmp_path, monkeypatch):
    db = sqlite3.connect(tmp_path / "studio.sqlite")
    db.execute(
        "CREATE TABLE originals(id INTEGER PRIMARY KEY, photo BLOB, directions TEXT, targets TEXT)"
    )
    db.execute(
        "INSERT INTO originals VALUES(4,?,?,?)",
        (b"original", json.dumps([["Ann", "thinks", "Hi"]]), "[[520,410]]"),
    )
    db.commit()
    db.close()
    client = create_app(tmp_path).test_client()
    assert client.post("/gallery/4/preview", headers=HEADERS).json["items"][0][
        "target"
    ] == [520, 410]
    buf = BytesIO()
    Image.new("RGB", (1024, 1024)).save(buf, "PNG")
    monkeypatch.setattr(images, "render", Mock(return_value=buf.getvalue()))
    assert (
        client.post(
            "/generate", headers=HEADERS, data={"prompt": 'Snow. Caption: "Winter"'}
        ).status_code
        == 200
    )
    assert (
        client.post("/gallery/1/preview", headers=HEADERS).json["items"][0]["target"]
        is None
    )
