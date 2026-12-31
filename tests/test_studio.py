import base64
import json
import logging
import sqlite3
from io import BytesIO
from unittest.mock import Mock

import pytest
from conftest import studio_client
from PIL import Image

from studio import images


def photo(color="red"):
    stream = BytesIO()
    Image.new("RGB", (20, 30), color).save(stream, "PNG")
    stream.seek(0)
    return stream


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-only")
    return studio_client(tmp_path)


def send(client, path, **data):
    return client.post(path, data=data, headers={"X-Studio": "1"})


def add(client, name, color="red"):
    return send(client, "/characters", name=name, photo=(photo(color), "photo.png"))


def test_match():
    assert images.match(
        "Annette, ANN LEE, Zoë's friend Ann. Zoë", ["Ann", "Ann Lee", "Zoë"]
    ) == ["Ann Lee", "Zoë", "Ann"]
    assert images.match("Anna", ["Ann"]) == []


def test_upload(client):
    assert add(client, "Lee").status_code == 200
    assert add(client, "LEE").status_code == 400
    assert (
        send(
            client, "/characters", name="Bad", photo=(BytesIO(b"bad"), "bad.png")
        ).status_code
        == 400
    )
    for i in range(99):
        assert add(client, str(i)).status_code == 200
    page = client.get("/").data
    assert b"100 / 100" in page and b'action="/characters"' not in page
    assert add(client, "Too many").status_code == 400
    assert send(client, "/remove/1").status_code == 200
    assert client.get("/characters/1").status_code == 404
    page = client.get("/").data
    assert b"99 / 100" in page and b'action="/characters"' in page
    assert add(client, "Lee").status_code == 200


def test_flow(client, tmp_path, monkeypatch):
    for name, color in [("Mara", "blue"), ("Ben", "red"), ("Sam", "green")]:
        add(client, name, color)
    assert b"Mara" in client.get("/").data
    prompt = "Ben beside mara and Ben"
    assert send(client, "/matches", prompt=prompt).json["names"] == ["Ben", "Mara"]
    png = photo().read()
    response = Mock(status_code=200)
    response.json.return_value = {
        "data": [{"b64_json": base64.b64encode(png).decode()}]
    }
    post = Mock(return_value=response)
    monkeypatch.setattr(images.requests, "post", post)
    assert send(client, "/generate", prompt=prompt, mode="low").status_code == 200
    args, kwargs = post.call_args
    body = kwargs["json"]
    assert args[0].endswith("/images/edits")
    assert body["moderation"] == "low" and body["quality"] == "max"
    assert 'Image 1 = "Ben"' in body["prompt"]
    assert 'Image 2 = "Mara"' in body["prompt"]
    assert [base64.b64decode(x["image_url"].split(",")[1]) for x in body["images"]] == [
        client.get(f"/characters/{i}").data for i in (2, 1)
    ]
    reopened = studio_client(tmp_path)
    assert reopened.get("/gallery/1").data == png
    page = reopened.get("/").data
    assert prompt.encode() in page and b"download=" in page and b"test-only" not in page
    assert send(client, "/generate", prompt="a lake").status_code == 200
    args, kwargs = post.call_args
    assert args[0].endswith("/generations")
    assert "images" not in kwargs["json"] and kwargs["json"]["moderation"] == "auto"


def test_guards(client, monkeypatch):
    assert client.post("/generate").status_code == 403
    assert client.get("/", headers={"Host": "evil.example"}).status_code == 400
    assert send(client, "/generate", prompt=" ").status_code == 400
    assert send(client, "/generate", prompt="a", mode="off").status_code == 400
    monkeypatch.delenv("OPENAI_API_KEY")
    assert "OPENAI_API_KEY" in send(client, "/generate", prompt="a").json["error"]


@pytest.mark.parametrize("status", [200, 400, 401, 403, 429, 500])
def test_errors(status, client, monkeypatch):
    response = Mock(status_code=status)
    response.json.return_value = {"data": []}
    monkeypatch.setattr(images.requests, "post", Mock(return_value=response))
    result = send(client, "/generate", prompt="test")
    assert result.status_code == 400 and b"test-only" not in result.data
    assert client.get("/gallery/1").status_code == 404


def test_delete_gallery_image(client, monkeypatch, tmp_path):
    add(client, "Mara")
    reference = client.get("/characters/1").data
    png = photo().read()
    monkeypatch.setattr(images, "render", Mock(return_value=png))
    for i in range(13):
        send(client, "/generate", prompt=f"Mara in scene {i}")
    page = client.get("/?page=2").data
    path = "/gallery/1/delete"
    assert path.encode() in page and b'data-page="1"' in page
    assert client.get(path).status_code == 405
    assert client.post(path).status_code == 403
    assert client.get("/gallery/1").data == png
    assert send(client, path, album=1, permanent=1).status_code == 200
    assert send(client, path, album=1, permanent=1).status_code == 200
    reopened = studio_client(tmp_path)
    assert reopened.get("/gallery/1").status_code == 404
    assert reopened.get("/characters/1").data == reference
    assert reopened.get("/gallery/2").data == png
    home = reopened.get("/").data
    assert home.count(b"Download PNG") == 12
    assert b"Older" not in home and b"Mara in scene 0" not in home


def test_rejection_details(client, monkeypatch):
    response = Mock(status_code=400)
    response.json.return_value = {
        "error": {
            "message": "Request blocked. test-only sk-proj-example Bearer example",
            "code": "moderation_blocked",
            "moderation_details": {
                "moderation_stage": "output",
                "categories": ["violence", "harassment"],
            },
            "internal": "private debug data",
        }
    }
    monkeypatch.setattr(images.requests, "post", Mock(return_value=response))
    result = send(client, "/generate", prompt="test")
    assert result.status_code == 400
    message = result.json["error"]
    assert "Request blocked." in message and "moderation_blocked" in message
    assert "Moderation stage: output" in message
    assert "Categories: violence, harassment" in message
    assert all(s not in message for s in ("test-only", "example", "private debug data"))
    assert client.get("/gallery/1").status_code == 404


def test_rejection_without_message():
    response = Mock(status_code=400)
    response.json.return_value = {
        "error": {
            "code": "moderation_blocked",
            "moderation_details": {"moderation_stage": "input"},
        }
    }
    assert "Moderation stage: input" in images.rejection_message(response, "test-only")
    response.json.side_effect = ValueError("bad response")
    assert "Request rejected" in images.rejection_message(response, "test-only")
    response.status_code = 401
    response.json.reset_mock()
    assert "API key" in images.rejection_message(response, "test-only")
    response.json.assert_not_called()


@pytest.mark.parametrize("ref", [False, True])
@pytest.mark.parametrize(
    "quality,detail,side", [("high", "max", 1024), ("low", "low", 816)]
)
def test_presets(client, monkeypatch, ref, quality, detail, side):
    if ref:
        add(client, "Mara")
    png = BytesIO()
    Image.new("RGB", (side, side), "blue").save(png, "PNG")
    result = Mock(status_code=200)
    result.json.return_value = {
        "data": [{"b64_json": base64.b64encode(png.getvalue()).decode()}]
    }
    post = Mock(return_value=result)
    monkeypatch.setattr(images.requests, "post", post)
    response = send(
        client, "/generate", prompt='Mara says: "Hello!"', mode="auto", quality=quality
    )
    assert response.status_code == 200
    body = post.call_args.kwargs["json"]
    assert body["quality"] == detail and body["size"] == f"{side}x{side}"
    assert body["moderation"] == "auto" and ("images" in body) == ref
    assert send(client, "/gallery/1/aim", index=0, x=500, y=600).status_code == 200
    assert Image.open(BytesIO(client.get("/gallery/1").data)).size == (side, side)
    page = client.get("/").data
    assert (b"Reuse prompt at High" in page) == (quality == "low")
    assert f"{quality.capitalize()} quality".encode() in page


def test_invalid_quality(client, monkeypatch):
    post = Mock()
    monkeypatch.setattr(images.requests, "post", post)
    assert send(client, "/generate", prompt="test", quality="bad").status_code == 400
    post.assert_not_called()


def test_existing_gallery_upgrade(tmp_path):
    db = sqlite3.connect(tmp_path / "studio.sqlite")
    db.execute(
        "CREATE TABLE gallery(id INTEGER PRIMARY KEY,prompt TEXT,mode TEXT,names TEXT,created TEXT,photo BLOB)"
    )
    original = photo().read()
    db.execute("INSERT INTO gallery VALUES(1,'Lake','auto','','',?)", (original,))
    db.commit()
    db.close()
    for _ in range(2):
        client = studio_client(tmp_path)
        assert b"High quality" in client.get("/").data
        assert client.get("/gallery/1").data == original


def test_interleaved_references_and_debug_log(client, monkeypatch, caplog):
    for name, color in [
        ("Ann", "blue"),
        ("Mark", "red"),
        ("Ann Lee", "green"),
        ("Sue", "yellow"),
    ]:
        add(client, name, color)
    prompt = (
        'Caption: "Sue alone"\nANN LEE says: "Local words"\n'
        'Mark stands beside Ann Lee.\nAnn thinks: "Hidden"\nMark smiles.'
    )
    order = ["Ann Lee", "Mark", "Ann"]
    assert send(client, "/matches", prompt=prompt).json["names"] == order
    response = Mock(status_code=400)
    response.json.return_value = {"error": {"message": "Synthetic rejection"}}
    post = Mock(return_value=response)
    monkeypatch.setattr(images.requests, "post", post)
    with caplog.at_level(logging.DEBUG, logger="studio.references"):
        assert send(client, "/generate", prompt=prompt).status_code == 400
    body = post.call_args.kwargs["json"]
    entries = [
        json.loads(r.getMessage())
        for r in caplog.records
        if r.name == "studio.references"
    ]
    assert entries == [
        {
            "references": [
                {"image": i, "name": name} for i, name in enumerate(order, 1)
            ],
            "prompt": body["prompt"],
        }
    ]
    assert len(body["images"]) == 3
    for i, (name, ident) in enumerate(zip(order, [3, 2, 1], strict=True), 1):
        assert f'Image {i} = "{name}"' in body["prompt"]
        encoded = body["images"][i - 1]["image_url"].split(",")[1]
        assert base64.b64decode(encoded) == client.get(f"/characters/{ident}").data
        assert encoded not in caplog.text
    for excluded in (
        "test-only",
        "data:image",
        "Sue",
        "Local words",
        "Hidden",
        "Synthetic rejection",
    ):
        assert excluded not in caplog.text


def test_debug_log_redacts_secrets_before_transport(client, monkeypatch, caplog):
    def fail(*args, **kwargs):
        entry = json.loads(caplog.records[-1].getMessage())
        assert entry["references"] == []
        assert "Scene: " in entry["prompt"]
        assert "test-only" not in entry["prompt"]
        assert "example" not in entry["prompt"]
        assert "payload" not in entry["prompt"]
        raise images.requests.Timeout()

    monkeypatch.setattr(images.requests, "post", fail)
    with caplog.at_level(logging.DEBUG, logger="studio.references"):
        result = send(
            client,
            "/generate",
            prompt="test-only sk-example Bearer example data:image/jpeg;base64,payload",
        )
    assert result.status_code == 400 and "Connection failed" in result.json["error"]
