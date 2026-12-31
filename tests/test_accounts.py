from contextlib import closing
from io import BytesIO
from unittest.mock import Mock

import pytest
from PIL import Image
from werkzeug.security import check_password_hash

from studio import create_app, images, storage

INITIAL = "synthetic setup"
PASSWORD = "synthetic replacement"


def post(client, path, **data):
    return client.post(path, data=data, headers={"X-Studio": "1"})


def login(client, name, password):
    return post(client, "/login", username=name, password=password)


def activate(client, name, password):
    assert login(client, name, password).json == {"url": "/account"}
    with client.session_transaction() as session:
        client.environ_base["HTTP_X_ACCOUNT"] = str(session["uid"])
    assert post(
        client, "/account/password", password=password, new=PASSWORD, repeat=PASSWORD
    ).json == {"url": "/"}


@pytest.fixture
def app(tmp_path):
    storage.setup(tmp_path, INITIAL)
    app = create_app(tmp_path)
    app.testing = True
    return app


@pytest.fixture
def manager(app):
    client = app.test_client()
    activate(client, "MDR", INITIAL)
    return client


def test_gate_and_protection(app, tmp_path, monkeypatch):
    client = app.test_client()
    render = Mock()
    monkeypatch.setattr(images, "render", render)
    assert client.get("/", follow_redirects=True).request.path == "/login"
    assert client.post("/register").status_code == 403
    for name in ("Mdr", " mdr ", "../escape", ""):
        assert post(client, "/register", username=name).status_code == 400
    assert login(client, "mdr", "wrong").status_code == 400
    for expected in (401, 403):
        for path in (
            "/stories",
            "/characters/1",
            "/gallery/1",
            "/gallery/1/original",
            "/galleries",
            "/pdfs",
            "/pdfs/1",
            "/pdfs/new",
            "/pdfs/1/edit",
        ):
            assert client.get(path).status_code == expected
        for path in (
            "/stories",
            "/matches",
            "/generate",
            "/characters",
            "/remove/1",
            "/gallery/1/save",
            "/gallery/1/aim",
            "/gallery/1/preview",
            "/gallery/1/delete",
            "/galleries/images",
            "/galleries",
            "/pdfs/generate",
            "/pdfs/1/delete",
            "/pdfs/1/generate",
            "/account/delete",
            "/accounts",
        ):
            assert post(client, path, prompt="blocked").status_code == expected
        if expected == 401:
            response = login(client, "mdr", INITIAL)
            cookie = response.headers["Set-Cookie"]
            assert (
                "HttpOnly" in cookie
                and "SameSite=Strict" in cookie
                and INITIAL not in cookie
            )
            client.environ_base["HTTP_X_ACCOUNT"] = "1"
    render.assert_not_called()
    assert b"Replace your temporary" in client.get("/", follow_redirects=True).data
    for new in (INITIAL, "short", PASSWORD):
        assert (
            post(
                client,
                "/account/password",
                password=INITIAL,
                new=new,
                repeat="mismatch" if new == PASSWORD else new,
            ).status_code
            == 400
        )
    assert post(client, "/logout").status_code == 200
    activate(client, "mdr", INITIAL)
    for action in ("reset", "suspend", "reactivate", "delete"):
        assert post(client, "/accounts", action=action, id=1).status_code == 403
    assert (
        post(
            client, "/account/delete", password=PASSWORD, confirm="DELETE mdr"
        ).status_code
        == 403
    )
    with pytest.raises(ValueError):
        storage.setup(tmp_path, "overwrite")
    assert client.get("/").status_code == 200


def test_lifecycle(app, manager, tmp_path):
    user = app.test_client()
    initial = post(user, "/register", username="Alex").json["temporary"]
    assert (
        post(manager, "/accounts", action="create", username="alex").status_code == 400
    )
    second = post(manager, "/accounts", action="create", username="Bea").json[
        "temporary"
    ]
    assert initial != second
    activate(user, "alex", initial)
    assert user.get("/accounts").status_code == 403
    assert post(user, "/accounts", action="reset", id=3).status_code == 403
    with closing(storage.connect(tmp_path / "accounts/users.sqlite")) as db:
        rows = db.execute("SELECT * FROM users ORDER BY id").fetchall()
        assert rows[0]["password"] != rows[1]["password"]
        assert all(check_password_hash(row["password"], PASSWORD) for row in rows[:2])
        assert rows[1]["last_login"] and rows[2]["last_login"] is None
    assert post(manager, "/accounts", action="suspend", id=2).status_code == 200
    assert login(app.test_client(), "Alex", PASSWORD).status_code == 400
    assert post(manager, "/accounts", action="reactivate", id=2).status_code == 200
    assert user.get("/pdfs").status_code == 401
    assert login(user, "Alex", PASSWORD).json["url"] == "/"
    reset = post(manager, "/accounts", action="reset", id=2).json["temporary"]
    assert reset not in (initial, second)
    assert user.get("/gallery/1").status_code == 401
    assert login(user, "Alex", PASSWORD).status_code == 400
    activate(user, "Alex", reset)
    old = user.get_cookie("studio_session").value
    assert post(user, "/logout").status_code == 200
    user.set_cookie("studio_session", old)
    assert user.get("/galleries").status_code == 401


def fill(client, monkeypatch):
    out = BytesIO()
    Image.new("RGB", (128, 128), "orange").save(out, "PNG")
    monkeypatch.setattr(images, "render", Mock(return_value=out.getvalue()))
    assert (
        post(
            client,
            "/characters",
            name="Private",
            photo=(BytesIO(out.getvalue()), "pic.png"),
        ).status_code
        == 200
    )
    assert (
        post(client, "/generate", prompt='Private. Caption: "Test"').status_code == 200
    )
    assert (
        post(client, "/galleries", action="create", name="Collection").status_code
        == 200
    )
    assert (
        post(
            client, "/galleries/images", action="copy", album=1, destination=2, image=1
        ).status_code
        == 200
    )
    assert (
        post(client, "/pdfs/generate", album=2, image=1, title="Book").json["id"] == 1
    )


def test_isolation_and_self_delete(app, manager, tmp_path, monkeypatch):
    user = app.test_client()
    activate(user, "Alex", post(user, "/register", username="Alex").json["temporary"])
    fill(user, monkeypatch)
    story = user.post(
        "/stories",
        json={"title": "Secret story", "premise": "Snow"},
        headers={"X-Studio": "1"},
    ).json["id"]
    assert b"Secret story" not in manager.get("/stories").data
    assert manager.get("/stories/" + story).status_code == 404
    cast_url = f"/stories/{story}/characters"
    board_url = f"/stories/{story}/storyboard"
    assert manager.get(board_url).status_code == 404
    assert (
        manager.post(
            board_url, json={"action": "propose"}, headers={"X-Studio": "1"}
        ).status_code
        == 404
    )
    assert manager.get(cast_url).status_code == 404
    assert manager.get("/?story=" + story).status_code == 404
    assert post(manager, cast_url, revision=1, name="Sam").status_code == 404
    assert (
        post(
            manager,
            cast_url + "/preview",
            revision=1,
            description="Pilot",
            approve="yes",
        ).status_code
        == 404
    )
    assert (
        manager.post(
            "/stories/" + story,
            json={"action": "delete", "confirm": story, "revision": 1},
            headers={"X-Studio": "1"},
        ).status_code
        == 404
    )
    assert user.get("/stories/" + story).status_code == 200
    paths = ("/gallery/1", "/characters/1", "/gallery/1/original", "/pdfs/1")
    for path in paths:
        assert manager.get(path).status_code == 404
    assert b"Private" not in manager.get("/").data
    assert b"Collection" not in manager.get("/galleries").data
    assert b"Book" not in manager.get("/pdfs").data
    assert post(manager, "/matches", prompt="Private").json["names"] == []
    assert post(manager, "/gallery/1/save").status_code == 404
    post(manager, "/remove/1")
    post(manager, "/pdfs/1/delete")
    assert (
        manager.post(
            "/remove/1", headers={"X-Studio": "1", "X-Account": "2"}
        ).status_code
        == 403
    )
    for path in paths:
        assert user.get(path).status_code == 200
    fill(manager, monkeypatch)
    for password, confirm in (("wrong", "DELETE Alex"), (PASSWORD, "DELETE someone")):
        assert (
            post(
                user, "/account/delete", password=password, confirm=confirm
            ).status_code
            == 400
        )
    old = user.get_cookie("studio_session").value
    assert (
        post(
            user, "/account/delete", password=PASSWORD, confirm="DELETE Alex"
        ).status_code
        == 200
    )
    assert not (tmp_path / "accounts/2").exists()
    assert post(user, "/register", username="Alex").status_code == 200
    user.set_cookie("studio_session", old)
    assert user.get("/pdfs").status_code == 401
    for path in paths:
        assert manager.get(path).status_code == 200


def test_stale_only(app, manager, tmp_path, monkeypatch):
    user = app.test_client()
    activate(user, "Alex", post(user, "/register", username="Alex").json["temporary"])
    fill(user, monkeypatch)
    data = dict(action="delete", id=2, confirm="DELETE Alex", password=PASSWORD)
    assert post(manager, "/accounts", **data).status_code == 403
    with closing(storage.connect(tmp_path / "accounts/users.sqlite")) as db, db:
        db.execute("UPDATE users SET last_login=datetime('now','-90 days') WHERE id=2")
    page = manager.get("/accounts").data
    assert b"Inactive" in page and b"KiB" in page and b"Alex" in page
    assert (
        post(manager, "/accounts", **(data | {"password": "wrong"})).status_code == 400
    )
    assert post(manager, "/accounts", **(data | {"confirm": ""})).status_code == 400
    assert post(manager, "/accounts", **data).status_code == 200
    assert user.get("/pdfs/1").status_code == 401
    assert not (tmp_path / "accounts/2").exists()


def test_migration_and_rollback(tmp_path, monkeypatch):
    source = tmp_path / "source"
    storage.setup(source, INITIAL)
    client = create_app(source).test_client()
    activate(client, "mdr", INITIAL)
    fill(client, monkeypatch)
    legacy = tmp_path / "studio.sqlite"
    original = (source / "accounts/1/studio.sqlite").read_bytes()
    legacy.write_bytes(original)
    with pytest.raises(RuntimeError):
        create_app(tmp_path)
    storage.setup(tmp_path, INITIAL)
    migrated = create_app(tmp_path).test_client()
    activate(migrated, "mdr", INITIAL)
    for path in ("/characters/1", "/gallery/1", "/gallery/1/original", "/pdfs/1"):
        assert migrated.get(path).data == client.get(path).data
    assert b"Book" in migrated.get("/pdfs/1/edit").data
    assert b"Private" in migrated.get("/?album=2").data
    with closing(storage.connect(tmp_path / "accounts/1/studio.sqlite")) as db:
        assert db.execute("SELECT count(*) FROM memberships").fetchone()[0] == 2
        assert tuple(
            db.execute("SELECT document,position,image FROM document_pages").fetchone()
        ) == (1, 1, 1)
    post(migrated, "/remove/1")
    storage.rollback(tmp_path)
    assert legacy.read_bytes() == original
    assert (tmp_path / "rolled-back/1/studio.sqlite").exists()
    with pytest.raises(RuntimeError):
        create_app(tmp_path)
    with pytest.raises(ValueError):
        storage.setup(tmp_path, "overwrite")


def test_failed_setup_preserves_original(tmp_path, monkeypatch):
    legacy = tmp_path / "studio.sqlite"
    storage.initialise(legacy)
    original = legacy.read_bytes()
    with monkeypatch.context() as patch:
        patch.setattr(storage, "initialise", Mock(side_effect=OSError("disk full")))
        with pytest.raises(OSError):
            storage.setup(tmp_path, INITIAL)
    assert legacy.read_bytes() == original
    assert not (tmp_path / "accounts").exists()
    storage.setup(tmp_path, INITIAL)
    assert create_app(tmp_path).test_client().get("/login").status_code == 200


def test_interrupted_deletion_resumes_on_restart(app, tmp_path, monkeypatch):
    user = app.test_client()
    activate(user, "Alex", post(user, "/register", username="Alex").json["temporary"])
    with monkeypatch.context() as patch:
        patch.setattr(
            storage, "remove_library", Mock(side_effect=OSError("interrupted"))
        )
        with pytest.raises(OSError):
            post(user, "/account/delete", password=PASSWORD, confirm="DELETE Alex")
    assert user.get("/pdfs").status_code == 401
    assert (tmp_path / "accounts/2").exists()
    create_app(tmp_path)
    assert not (tmp_path / "accounts/2").exists()
    assert (tmp_path / "accounts/1/studio.sqlite").is_file()


def test_busy_library_is_not_removed(app, monkeypatch):
    user = app.test_client()
    activate(user, "Alex", post(user, "/register", username="Alex").json["temporary"])
    other = app.test_client()
    login(other, "Alex", PASSWORD)
    other.environ_base["HTTP_X_ACCOUNT"] = "2"

    def render(*args, **kwargs):
        response = post(
            other, "/account/delete", password=PASSWORD, confirm="DELETE Alex"
        )
        assert "in use" in response.json["error"]
        return b"png"

    monkeypatch.setattr(images, "render", render)
    assert post(user, "/generate", prompt="busy").status_code == 200
    assert user.get("/gallery/1").data == b"png"
