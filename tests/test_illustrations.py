import base64
import json
import re
from io import BytesIO
from unittest.mock import Mock

import pytest
from conftest import studio_client
from PIL import Image

from studio import images, writing


def picture():
    stream = BytesIO()
    Image.new("RGB", (816, 816), "green").save(stream, "PNG")
    return stream.getvalue()


@pytest.fixture
def studio(tmp_path, monkeypatch):
    client = studio_client(tmp_path)
    client.environ_base["HTTP_X_STUDIO"] = "1"
    monkeypatch.setenv("OPENAI_API_KEY", "mock-key")
    http = Mock(
        return_value=Mock(
            status_code=200,
            json=lambda: {"data": [{"b64_json": base64.b64encode(picture()).decode()}]},
        )
    )
    monkeypatch.setattr(images.requests, "post", http)
    plan = Mock(
        return_value={
            "panels": [
                dict(
                    end=1,
                    description="Lee wears a red coat.",
                    characters=["Lee"],
                    dialogue="Lee: Good morning!",
                    caption="At dawn.",
                ),
                dict(end=2, description="The sun rises.", characters=[]),
            ]
        }
    )
    monkeypatch.setattr(writing, "request_json", plan)
    ident = client.post("/stories", json=dict(title="Sun", premise="Light")).json["id"]
    path = "/stories/" + ident
    board = path + "/storyboard"
    result = client.post(path, json=dict(action="confirm", revision=1)).json
    chapter = result["story"]["chapters"][0]["id"]
    assert (
        client.post(
            path,
            json=dict(
                action="save",
                chapter=chapter,
                prose="Lee waves. Morning comes.",
                revision=2,
            ),
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/characters",
            data=dict(name="Photo", photo=(BytesIO(picture()), "test.png")),
        ).status_code
        == 200
    )
    client.post(
        path + "/characters",
        data=dict(revision=3, name="Lee", ref="1", description="Short hair"),
    )

    def action(verb, status=200, **kwargs):
        r = client.post(
            board,
            json=dict(action=verb, revision=action.rev, chapter=chapter, **kwargs),
        )
        assert r.status_code == status, r.text[:250]
        if status == 200:
            action.rev = r.json["revision"]
        return r.json

    action.rev = 4
    action("propose")

    def get():
        page = client.get(path)
        return json.loads(re.search(r"data-story='([^']+)'", page.text)[1])["chapters"][
            0
        ]["board"]

    rows = get()
    rows[0]["approved"] = True
    action("save", panels=rows)
    return client, action, http, get, path


opts = dict(quality="low", style="graphic", paid=True, index=0)


def test_generate_review_and_ownership(studio):
    client, action, http, get, path = studio
    action("generate", 400, **(opts | {"index": 1}))
    action("generate", 400, **(opts | {"paid": False}))
    action("generate", 400, **(opts | {"style": "unknown"}))
    http.assert_not_called()
    first = action("generate", **opts)["versions"][0][0]["id"]
    body = http.call_args.kwargs["json"]
    assert "Lee wears a red coat." in body["prompt"]
    assert "graphic novel" in body["prompt"]
    assert "Good morning!" not in body["prompt"]
    assert body["size"] == "816x816"
    assert (
        base64.b64decode(body["images"][0]["image_url"].split(",")[1])
        == client.get("/characters/1").data
    )
    url = path + "/art/" + first
    assert client.get(url + "?clean=1").data == picture()
    assert client.get(url).mimetype == "image/png" and client.get(url).data != picture()
    assert b"Generate approved" in client.get(path + "/storyboard").data
    action("generate", 400, **opts)
    action("accept-image", 400, index=1, version=first)
    action("accept-image", index=0, version=first)
    versions = action("generate", regenerate=True, **(opts | {"quality": "high"}))[
        "versions"
    ][0]
    assert http.call_args.kwargs["json"]["quality"] == "max"
    assert [v["state"] for v in versions] == ["accepted", "available"]
    second = versions[1]["id"]
    action("accept-image", index=0, version=second)
    assert [v["state"] for v in get()[0]["versions"]] == ["available", "accepted"]
    action("reject-image", index=0, version=second)
    assert get()[0]["versions"][1]["state"] == "rejected"
    action("accept-image", index=0, version=first)
    rows = get()
    rows[0]["caption"] = "Night."
    rows[0]["versions"] = []
    action("save", panels=rows)
    assert get()[0]["versions"][0]["state"] == "available"
    assert http.call_count == 2
    other = client.post("/stories", json=dict(title="Other", premise="Other")).json[
        "id"
    ]
    assert client.get("/stories/" + other + "/art/" + first).status_code == 404
    assert (
        client.post(
            path,
            json=dict(
                action="delete", revision=action.rev, confirm=path.split("/")[-1]
            ),
        ).status_code
        == 200
    )
    assert client.get(url).status_code == 404


def test_panel_changes_preserve_versions_and_text(studio):
    client, action, http, get, path = studio
    key = action("generate", **opts)["versions"][0][0]["id"]
    action("duplicate", index=0)
    assert "versions" not in get()[1] and not get()[1]["approved"]
    action("before", index=0)
    action("after", index=3)
    rows = get()
    assert len(rows) == 5 and rows[1]["approved"]
    assert rows[1]["versions"][0]["id"] == key
    action("save", panels=rows)
    action("delete-panel", 400, index=1)
    action("delete-panel", index=1, confirm=True)
    assert client.get(path + "/art/" + key).status_code == 404
    assert "".join(row["source"] for row in get()) == "Lee waves. Morning comes."
    assert http.call_count == 1


def test_refusal_and_stale_generation(studio):
    client, action, http, get, path = studio
    first = action("generate", **opts)["versions"]
    http.return_value = Mock(
        status_code=400, json=lambda: {"error": {"message": "Rejected"}}
    )
    action("generate", 400, regenerate=True, **opts)
    assert get()[0]["versions"] == first[0]

    def race(*args, **kwargs):
        result = client.post(
            path, json=dict(action="rename", revision=action.rev, title="Newer")
        )
        assert result.status_code == 200
        return Mock(
            status_code=200,
            json=lambda: {"data": [{"b64_json": base64.b64encode(picture()).decode()}]},
        )

    http.side_effect = race
    action("generate", 409, regenerate=True, **opts)
    assert get()[0]["versions"] == first[0]


@pytest.mark.parametrize(
    "line", ['Mark thinks. "ABC"', "Mark thinks: “ABC”", "Mark THINKS. „ABC“"]
)
def test_thought_not_speech(line):
    from studio import illustrations, lettering

    panel = dict(characters=["Sue", "Mark"], dialogue=line + "\nSue: Wait!", caption="")
    thought, speech = illustrations.boxes(panel)
    assert thought.line == lettering.Line("Mark", "thinks", "ABC")
    assert speech.line == lettering.Line("Sue", "says", "Wait!")
    assert lettering.parse(line, ["Mark"])[1] == [thought.line]


def test_position_story_bubbles(studio):
    client, action, http, get, path = studio
    original = action("generate", **opts)["versions"][0][0]["id"]
    other = action("generate", regenerate=True, **opts)["versions"][0][1]["id"]
    rows = get()
    rows[0]["dialogue"] = 'Lee thinks. "ABC"'
    action("save", panels=rows)
    assert b"Edit text &amp; positions" in client.get(path + "/storyboard").data
    url = path + "/art/" + original
    initial = client.get(url).data
    raw = client.get(url + "?clean=1").data

    def preview(base):
        return client.post(base + "/preview", data=dict(revision=action.rev)).json[
            "items"
        ]

    items = preview(url)
    assert [item["label"] for item in items] == ["Caption", "Lee thinks"]
    assert items[1]["text"] == "ABC"
    for item, pos in zip(items, [[10, 800], [510, 230]], strict=True):
        item["pos"] = pos
    items[1]["target"] = [420, 710]
    data = dict(revision=action.rev, items=json.dumps(items))
    assert client.post(url + "/preview", data=data).json["items"][1]["rect"][:2] == [
        510,
        230,
    ]
    assert initial == client.get(url).data
    response = client.post(url + "/save", data=data)
    assert response.status_code == 200
    action.rev = response.json["revision"]
    assert client.post(url + "/save", data=data).status_code == 409
    assert preview(url)[0]["rect"][:2] == [10, 800]
    assert preview(url)[1]["target"] == [420, 710]
    assert client.get(url).data != initial
    assert client.get(url + "?clean=1").data == raw
    assert client.get(path + "/art/" + other).data == initial
    items[1]["target"] = [2000, 1]
    assert (
        client.post(
            url + "/save", data=dict(revision=action.rev, items=json.dumps(items))
        ).status_code
        == 400
    )
    rows = get()
    rows[0]["dialogue"] = 'Lee thinks: "Changed."'
    action("save", panels=rows)
    assert preview(url)[1]["text"] == "Changed."
    assert preview(url)[1]["target"] == [420, 710]
    assert http.call_count == 2


def test_edit_story_lettering(studio):
    client, action, http, get, path = studio
    rows = get()
    rows[0]["dialogue"] = 'Lee thinks. "ABC"\n\nSue: Wait!'
    action("save", panels=rows)
    version = action("generate", **opts)["versions"][0][0]["id"]
    action("accept-image", index=0, version=version)
    url = path + "/art/" + version
    original = client.get(url + "?clean=1").data
    assert b'id="words" readonly' not in client.get(path + "/storyboard").data
    items = client.post(url + "/preview", data=dict(revision=action.rev)).json["items"]
    for item in items:
        item["pos"] = item["rect"][:2]
    items[0]["text"] = "Night."
    items[1].update(text="Still here?", pos=[124, 234], target=[500, 470])
    items[2]["text"] = "No.\nWait."
    data = dict(revision=action.rev, items=json.dumps(items))
    assert client.post(url + "/save", data=data).status_code == 400
    items[2]["text"] = "Wait for me!"
    data["items"] = json.dumps(items)
    preview = client.post(url + "/preview", data=data).json["items"]
    assert preview[1]["text"] == "Still here?"
    assert get()[0]["dialogue"] == rows[0]["dialogue"]
    saved = client.post(url + "/save", data=data).json
    assert saved["lettering"] == dict(
        dialogue='Lee thinks. "Still here?"\n\nSue: Wait for me!',
        caption="Night.",
        approved=False,
    )
    assert get()[0]["versions"][0]["state"] == "available"
    assert client.post(url + "/save", data=data).status_code == 409
    reopened = client.post(
        url + "/preview", data=dict(revision=saved["revision"])
    ).json["items"]
    assert reopened[1]["label"] == "Lee thinks"
    assert reopened[1]["target"] == [500, 470]
    assert [item["text"] for item in reopened] == [
        "Night.",
        "Still here?",
        "Wait for me!",
    ]
    assert original == client.get(url + "?clean=1").data
    assert http.call_count == 1
