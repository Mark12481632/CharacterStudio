"""Authenticated clients for the existing resource regression suite."""

from studio import create_app, storage


def studio_client(root):
    first = not (root / "accounts").exists()
    if first:
        storage.setup(root, "synthetic-initial")
    app = create_app(root)
    app.testing = True
    client = app.test_client()
    client.environ_base["HTTP_X_ACCOUNT"] = "1"
    headers = {"X-Studio": "1"}
    password = "synthetic-permanent"
    assert (
        client.post(
            "/login",
            headers=headers,
            data={
                "username": "mdr",
                "password": "synthetic-initial" if first else password,
            },
        ).status_code
        == 200
    )
    if first:
        assert (
            client.post(
                "/account/password",
                headers=headers,
                data={
                    "password": "synthetic-initial",
                    "new": password,
                    "repeat": password,
                },
            ).status_code
            == 200
        )
    return client
