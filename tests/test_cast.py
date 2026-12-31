from io import BytesIO
from unittest.mock import Mock

import pytest
from conftest import studio_client
from PIL import Image

from studio import images


def png(color="green"):
    stream = BytesIO()
    Image.new("RGB", (40, 40), color).save(stream, "PNG")
    return stream.getvalue()


@pytest.fixture
def book(tmp_path, monkeypatch):
    client = studio_client(tmp_path)
    client.environ_base["HTTP_X_STUDIO"] = "1"
    monkeypatch.setenv("OPENAI_API_KEY", "mock-key")
    monkeypatch.setattr(
        images.requests, "post", Mock(side_effect=AssertionError("network"))
    )
    ident = client.post("/stories", json={"title": "Snow", "premise": "Winter"}).json[
        "id"
    ]
    return client, ident, f"/stories/{ident}/characters"


def test_mapping_and_render(book, monkeypatch):
    c, ident, path = book
    for name, color in [("Ice", "blue"), ("Sun", "yellow"), ("Other", "white")]:
        assert (
            c.post(
                "/characters",
                data=dict(name=name, photo=(BytesIO(png(color)), "x.png")),
            ).status_code
            == 200
        )
    assert b"Ice" in c.get(path).data
    params = dict(
        name="Sam",
        description="A pilot",
        height="5′7″",
        ref=["1", "2"],
        default="2",
        revision=1,
    )
    key = c.post(path, data=params).json["person"]
    assert c.post(path, data=params).status_code == 400
    assert b"A pilot" in c.get(path + "?person=" + key).data
    scene = c.get("/?story=" + ident)
    assert b"Sam" in scene.data and scene.data.index(
        b">Sun</option>"
    ) < scene.data.index(b">Ice</option>")
    render = Mock(return_value=png())
    monkeypatch.setattr(images, "render", render)
    data = dict(story=ident, story_revision="2", prompt="Sam looks out at the Sun")
    assert c.post("/matches", data=data).json["names"] == ["Sam"]
    for choice in ["1", "2"]:
        data["ref_" + key] = choice
        assert c.post("/generate", data=data).status_code == 200
        assert "170.18 cm" in render.call_args.args[1]
        assert render.call_args.args[3] == {"Sam": c.get("/characters/" + choice).data}
    data["ref_" + key] = "3"
    assert c.post("/generate", data=data).status_code == 400
    c.post("/remove/2")
    data["ref_" + key] = "2"
    assert c.post("/generate", data=data).status_code == 400
    assert b"Missing portrait" in c.get(path).data
    assert render.call_count == 2
    other = c.post("/stories", json={"title": "Rain", "premise": "Spring"}).json["id"]
    assert b">Sam</button>" not in c.get("/?story=" + other).data
    assert (
        c.post(path, data=dict(revision=2, person=key, action="remove")).status_code
        == 200
    )
    assert c.get("/characters/1").status_code == 200
    assert c.post("/generate", data=data).status_code == 400
    assert (
        c.post(
            "/stories/" + ident, json=dict(revision=3, action="delete", confirm=ident)
        ).status_code
        == 200
    )
    assert c.get(path).status_code == 404
    assert c.get("/characters/1").status_code == 200


def test_generate_preview(book, monkeypatch):
    c, ident, path = book
    render = Mock(return_value=png())
    monkeypatch.setattr(images, "render", render)
    params = dict(
        name="Sam", description="A pilot", height="5′7″", portrait="Sam_01", revision=1
    )
    key = c.post(path, data=params).json["person"]
    params.update(person=key, revision=2)
    assert (
        c.post(
            "/generate", data=dict(story=ident, story_revision=2, prompt="Sam runs")
        ).status_code
        == 400
    )
    assert c.post(path + "/preview", data=params).status_code == 400
    render.assert_not_called()
    response = c.post(path + "/preview", data=dict(params, approve="yes"))
    assert response.data == png()
    assert c.get("/characters/1").status_code == 404
    assert render.call_args.kwargs["quality"] == "low"
    params["generated"] = (BytesIO(response.data), "p.png")
    assert c.post(path, data=params).json["person"] == key
    assert b"Sam_01" in c.get("/?story=" + ident).data
    assert c.get("/characters/1").status_code == 200
    assert (
        c.post(
            path + "/preview",
            data=dict(approve="yes", revision=3, description="test", portrait="SAM_01"),
        ).status_code
        == 400
    )
    assert render.call_count == 1


def test_profile_scale_and_validation(book):
    from studio import profiles

    c, _, path = book
    assert (
        c.post(path, data=dict(name="A", height="5'12", revision=1)).status_code == 400
    )
    people = [
        dict(name="A", height="5′7″", build="Slim"),
        dict(name="B", height="5'10\""),
        dict(name="C", height="177.8 cm"),
        dict(name="D", age="45"),
    ]
    prompt = profiles.directions(["a", "B", "C"], people)
    assert "a is 7.62 cm shorter than B" in prompt
    assert "B is the same height as C" in prompt
    assert "Slim" in prompt and "45" not in prompt
    assert "shorter" not in profiles.directions(["A", "D"], people)
