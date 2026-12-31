import json
import re
from unittest.mock import Mock

import pytest
import requests
from conftest import studio_client

from studio import writing


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(
        writing.requests, "post", Mock(side_effect=AssertionError("unexpected network"))
    )
    client = studio_client(tmp_path)
    client.environ_base["HTTP_X_STUDIO"] = "1"
    return client


def new(client, genres=""):
    response = client.post(
        "/stories", json=dict(title="Snow", premise="The pass closes.", genres=genres)
    )
    assert response.status_code == 201
    return "/stories/" + response.json["id"]


def reopen(client, path):
    response = client.get(path)
    assert response.status_code == 200
    return json.loads(re.search(r"data-story='([^']+)'", response.text)[1])


def action(client, path, revision, action, status=200, **fields):
    response = client.post(path, json=dict(action=action, revision=revision, **fields))
    assert response.status_code == status, response.text
    return response.json.get("story") if response.is_json else None


def test_library(client):
    assert b"/stories" in client.get("/").data
    for values in (dict(title="Snow"), dict(title=" ", premise="X")):
        assert client.post("/stories", json=values).status_code == 400
    path = new(client)
    other = new(client)
    action(client, path, 1, "rename", title="<script>Ice</script>")
    assert b"&lt;script&gt;Ice" in client.get("/stories").data
    action(client, path, 2, "archive")
    assert b'data-archived="1"' in client.get("/stories").data
    action(client, path, 3, "restore")
    assert b'data-archived="1"' not in client.get("/stories").data
    action(client, path, 4, "delete", 400, confirm=other.split("/")[-1])
    action(client, path, 3, "delete", 409, confirm=path.split("/")[-1])
    action(client, path, 4, "delete", confirm=path.split("/")[-1])
    assert client.get(path).status_code == 404
    assert client.get(other).status_code == 200


def test_genres_and_review(client, monkeypatch, tmp_path):
    ai = Mock(
        side_effect=[
            ("What does icepunk mean?", ""),
            ("Ready to save.", "Frozen mystery"),
            ("A motive", "Betrayal"),
            ("A twist", "Fog"),
        ]
    )
    monkeypatch.setattr(writing, "write", ai)
    path = new(client, "noir, icepunk, ")
    assert reopen(client, path)["genres"] == ["noir", "icepunk"]
    action(client, path, 1, "chat", 400, message="Plot?")
    action(client, path, 1, "confirm", 400, interpretation="skip")
    ai.assert_not_called()
    action(client, path, 1, "interpret")
    action(client, path, 2, "confirm", 400)
    action(client, path, 2, "interpret", message="Frozen cities")
    draft = reopen(client, path)
    assert draft["history"][1]["message"] == "Frozen cities"
    assert draft["interpretation"] == "Frozen mystery"
    assert not draft["confirmed"]
    story = action(client, path, 3, "confirm")
    chapter = story["chapters"][0]["id"]
    story = action(
        client, path, 4, "chat", chapter=chapter, message="Start", prose="Cold."
    )
    assert story["chapters"][0]["prose"] == "Cold."
    action(client, path, 5, "reject", chapter=chapter, turn=2)
    action(client, path, 6, "accept", 400, chapter=chapter, turn=2, passage="Betrayal")
    action(client, path, 6, "chat", chapter=chapter, message="More")
    context = ai.call_args.args[1]["story"]
    assert context["interpretation"] == "Frozen mystery"
    assert context["history"][2]["decision"] == "rejected"
    action(client, path, 7, "accept", chapter=chapter, turn=3, passage="Mist.")
    action(client, path, 8, "accept", 400, chapter=chapter, turn=3, passage="Again")
    story = reopen(studio_client(tmp_path), path)
    assert story["chapters"][0]["prose"] == "Cold.\n\nMist."
    assert story["history"][3]["proposal"] == "Fog"
    assert story["history"][3]["accepted"] == "Mist."
    assert not story["chapters"][0]["approved"]


def test_chapters(client, monkeypatch):
    path = new(client)
    action(client, path, 1, "interpret", 400)
    first = action(client, path, 1, "confirm")["chapters"][0]["id"]
    action(client, path, 2, "remove", 400, chapter=first, confirm=first)
    action(client, path, 2, "save", chapter=first, prose="🌙snow")
    action(client, path, 3, "approve", chapter=first)
    assert b'data-stage="Approved"' in client.get("/stories").data
    action(client, path, 4, "split", 400, chapter=first, offset=1, title="Bad")
    split = action(client, path, 4, "split", chapter=first, offset=2, title="Night")
    assert [c["prose"] for c in split["chapters"]] == ["🌙", "snow"]
    second = split["chapters"][1]["id"]
    action(client, path, 5, "up", chapter=second)
    assert reopen(client, path)["chapters"][0]["id"] == second
    action(client, path, 6, "down", chapter=second)
    action(client, path, 7, "name", chapter=first, title="Moon")
    ai = Mock(return_value=("Discussion", ""))
    monkeypatch.setattr(writing, "write", ai)
    action(client, path, 8, "summary", chapter=second)
    action(client, path, 9, "division", chapter=second)
    merged = action(client, path, 10, "merge", chapter=first)
    assert merged["chapters"] == [
        dict(id=first, title="Moon", prose="🌙\n\nsnow", approved=False)
    ]
    assert all(t["chapter"] == first for t in merged["history"])
    added = action(client, path, 11, "add", chapter=first, title="Dawn")
    last = added["chapters"][1]["id"]
    action(client, path, 12, "remove", 400, chapter=last)
    action(client, path, 12, "remove", chapter=last, confirm=last)
    assert reopen(client, path)["chapters"] == merged["chapters"]


def test_provider(client, monkeypatch):
    path = new(client)
    chapter = action(client, path, 1, "confirm")["chapters"][0]["id"]
    data = dict(chapter=chapter, message="Next?")
    action(client, path, 2, "chat", 400, **data)
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-secret")
    response = Mock(status_code=200)
    response.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": json.dumps(
                        {"discussion": "Discuss", "proposal": "Prose"}
                    )
                }
            }
        ]
    }
    post = Mock(return_value=response)
    monkeypatch.setattr(writing.requests, "post", post)
    story = action(client, path, 2, "chat", **data)
    assert story["history"][0]["proposal"] == "Prose"
    params = post.call_args.kwargs
    assert params["headers"]["Authorization"] == "Bearer synthetic-secret"
    assert not params["json"]["store"]
    assert "synthetic-secret" not in json.dumps(params["json"])
    assert "The pass closes." in params["json"]["messages"][1]["content"]
    for error in (
        Mock(status_code=401, text="synthetic-secret"),
        requests.Timeout("synthetic-secret"),
        Mock(status_code=200, json=lambda: {}),
    ):
        post.side_effect = [error]
        result = client.post(path, json=dict(action="chat", revision=3, **data))
        assert result.status_code == 400 and "synthetic-secret" not in result.text
    assert reopen(client, path) == story


def test_draft_edits_and_racing_save(client, monkeypatch):
    path = new(client, "noir")
    monkeypatch.setattr(writing, "write", Mock(return_value=("Discuss", "Proposed")))
    action(client, path, 1, "interpret")
    action(client, path, 2, "interpret", message="Fog")
    assert not reopen(client, path)["confirmed"]
    chapter = action(client, path, 3, "confirm")["chapters"][0]["id"]
    action(client, path, 4, "opening", chapter=chapter)
    action(client, path, 5, "save", chapter=chapter, edits={"2": "Edited"})
    story = reopen(client, path)
    assert story["history"][2]["draft"] == "Edited"
    assert story["chapters"][0]["prose"] == ""

    def race(task, context):
        action(client, path, 6, "save", chapter=chapter, prose="Newer")
        return "Late", "Discarded"

    monkeypatch.setattr(writing, "write", race)
    action(client, path, 6, "chat", 409, chapter=chapter, message="Continue")
    assert reopen(client, path)["chapters"][0]["prose"] == "Newer"


def test_brief_without_genres(client, monkeypatch):
    path = new(client)
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-secret")
    response = Mock(status_code=200)
    response.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": json.dumps(
                        {"discussion": "Ready to save", "proposal": "A winter mystery."}
                    )
                }
            }
        ]
    }
    monkeypatch.setattr(writing.requests, "post", Mock(return_value=response))
    story = action(client, path, 1, "interpret")
    assert story["interpretation"] == "A winter mystery."
    assert story["history"][0]["discussion"] == "Ready to save"
    assert action(client, path, 2, "confirm")["confirmed"]
    action(client, path, 3, "interpret", 400)


def test_board(client, monkeypatch):
    from io import BytesIO

    from PIL import Image

    path = new(client)
    route = path + "/storyboard"
    assert client.get(route).status_code == 200
    first = action(client, path, 1, "confirm")["chapters"][0]["id"]
    second = action(client, path, 2, "add", chapter=first, title="Arrival")["chapters"][
        1
    ]["id"]
    text = "‘Wait!’\n\nA train arrived.  Lee ran."
    action(client, path, 3, "save", chapter=second, prose=text)
    for name in ["Old", "New"]:
        photo = BytesIO()
        Image.new("RGB", (10, 10), "blue").save(photo, "PNG")
        photo.seek(0)
        assert (
            client.post(
                "/characters", data={"name": name, "photo": (photo, "p.png")}
            ).status_code
            == 200
        )
    person = client.post(
        path + "/characters", data=dict(name="Lee", ref=["1", "2"], revision=4)
    ).json["person"]
    model = Mock(
        return_value={
            "panels": [
                dict(end=1, description="Station", characters=[], approved=True),
                dict(
                    end=3,
                    description="Lee runs",
                    characters=["Lee", "Porter"],
                    dialogue="Lee: Hi",
                    caption="Morning",
                ),
            ]
        }
    )
    monkeypatch.setattr(writing, "request_json", model)
    action(client, route, 5, "propose", 400, chapter=first)
    model.assert_not_called()
    action(client, route, 5, "propose", chapter=second)
    assert len(model.call_args.args[1]["segments"]) == 3
    page = client.get(route + "?chapter=" + second)
    assert b"Lee runs" in page.data and b"Save storyboard" in page.data
    chapters = reopen(client, path)["chapters"]
    assert "board" not in chapters[0]
    panels = chapters[1]["board"]
    assert "".join(p["source"] for p in panels) == text
    assert not any(p["approved"] for p in panels)
    assert panels[1]["portraits"] == {person: 1}
    panels[1].update(
        description="Raincoat", approved=True, source="forged", portraits={person: 999}
    )
    action(client, route, 6, "save", 400, chapter=second, panels=panels)
    panels[1]["portraits"] = {person: 2}
    action(client, route, 6, "save", chapter=second, panels=panels)
    action(client, route, 6, "save", 409, chapter=second, panels=panels)
    stored = reopen(client, path)["chapters"][1]["board"][1]
    assert stored["approved"] and stored["portraits"] == {person: 2}
    assert stored["source"] == "A train arrived.  Lee ran."
    assert stored["description"] == "Raincoat"
    action(client, route, 7, "propose", 400, chapter=second)
    model.return_value["panels"].pop()
    action(client, route, 7, "propose", 400, chapter=second, replace=True)
    assert reopen(client, path)["chapters"][1]["board"][1] == stored
    action(client, path, 7, "save", chapter=second, prose="Later")
    action(client, route, 8, "save", 400, chapter=second, panels=panels)
    assert b"read-only" in client.get(route + "?chapter=" + second).data


def test_board_race(client, monkeypatch):
    path = new(client)
    chapter = action(client, path, 1, "confirm")["chapters"][0]["id"]
    action(client, path, 2, "save", chapter=chapter, prose="Train")

    def late(*args):
        action(client, path, 3, "save", chapter=chapter, prose="New text")
        return {"panels": [dict(end=1, description="Station", characters=[])]}

    monkeypatch.setattr(writing, "request_json", late)
    action(client, path + "/storyboard", 3, "propose", 409, chapter=chapter)
    saved = reopen(client, path)["chapters"][0]
    assert saved["prose"] == "New text" and "board" not in saved
