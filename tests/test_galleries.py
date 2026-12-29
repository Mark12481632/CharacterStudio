import sqlite3

import pytest

from studio import create_app, images


def post(client, path="/galleries", **data):
    return client.post(path, data=data, headers={"X-Studio": "1"})


def change(client, action, source, images, dest=None, confirm=()):
    return post(
        client,
        "/galleries/images",
        action=action,
        album=source,
        image=images,
        destination=dest or "",
        permanent=list(confirm),
    )


def ids(client, album):
    import re

    page = client.get(f"/?album={album}")
    assert page.status_code == 200
    return {int(v) for v in re.findall(rb'name="image" value="(\d+)"', page.data)}


@pytest.fixture
def client(tmp_path, monkeypatch):
    app = create_app(tmp_path)
    app.testing = True
    client = app.test_client()
    monkeypatch.setattr(images, "render", lambda *a, **kw: b"png")
    for i in range(3):
        assert post(client, "/generate", prompt=f"Scene {i}").status_code == 200
    for name in ["Travel", "Friends"]:
        assert post(client, action="create", name=name).status_code == 200
    return client


def test_manager(client):
    assert b"Gallery (3)" in client.get("/galleries").data
    assert client.post("/galleries").status_code == 403
    for action in ["rename", "delete"]:
        assert post(client, action=action, album=1, name="Hidden").status_code == 400
    for name in ["  GALLERY ", " ", "friends", "x" * 61]:
        assert post(client, action="create", name=name).status_code == 400
    assert post(client, action="rename", album=2, name=" friends ").status_code == 400
    assert (
        post(client, action="rename", album=2, name="Family & friends").status_code
        == 200
    )
    assert b"Family &amp; friends (0)" in client.get("/galleries").data
    assert client.get("/?album=999").status_code == 404


def test_roundtrips(client, tmp_path):
    assert change(client, "copy", 1, [1, 2, 2], 2).json["added"] == 2
    assert change(client, "copy", 1, [1, 2], 2).json["added"] == 0
    assert ids(client, 1) == {1, 2, 3} and ids(client, 2) == {1, 2}
    assert change(client, "move", 1, [1, 3], 2).json == {
        "added": 1,
        "removed": 2,
        "deleted": 0,
    }
    assert ids(client, 1) == {2} and ids(client, 2) == {1, 2, 3}
    reopened = create_app(tmp_path).test_client()
    assert ids(reopened, 1) == {2}
    assert change(reopened, "move", 2, [1], 3).status_code == 200
    assert change(reopened, "copy", 3, [1], 1).status_code == 200
    assert change(reopened, "move", 2, [3], 1).status_code == 200
    assert ids(reopened, 1) == {1, 2, 3} and ids(reopened, 3) == {1}
    assert ids(reopened, 2) == {2}


def test_delete_gallery_rescues_exclusive_images(client):
    change(client, "move", 1, [1, 2, 3], 2)
    change(client, "copy", 2, [2], 3)
    change(client, "copy", 2, [3], 1)
    assert post(client, action="delete", album=2).json == {"returned": 1}
    assert ids(client, 1) == {1, 3} and ids(client, 3) == {2}
    assert client.get("/?album=2").status_code == 404


def test_final_reference_and_atomic_failure(client, tmp_path):
    with sqlite3.connect(tmp_path / "studio.sqlite") as db:
        db.execute("INSERT INTO originals(id,photo) VALUES(1,?)", (b"clean",))
    change(client, "copy", 1, [1], 2)
    assert post(client, "/gallery/1/delete", album=1).status_code == 200
    assert client.get("/gallery/1/original").data == b"clean"
    assert client.get("/gallery/1").data == b"png"
    assert change(client, "delete", 2, [1]).status_code == 400
    assert ids(client, 2) == {1}
    assert change(client, "delete", 2, [1], confirm=[1]).json["deleted"] == 1
    assert client.get("/gallery/1").status_code == 404
    assert client.get("/gallery/1/original").status_code == 404
    assert change(client, "move", 1, [2, 999], 3).status_code == 400
    assert change(client, "copy", 1, [2], 1).status_code == 400
    assert change(client, "move", 1, [2], 999).status_code == 400
    assert change(client, "delete", 1, [2, 3], confirm=[2]).status_code == 400
    assert ids(client, 1) == {2, 3} and not ids(client, 3)
    change(client, "copy", 1, [2], 3)
    assert change(client, "delete", 1, [2, 3], confirm=[3]).json["deleted"] == 1
    assert ids(client, 3) == {2} and not ids(client, 1)
    assert post(client, "/generate", prompt="New").status_code == 200
    assert ids(client, 1) == {4}
