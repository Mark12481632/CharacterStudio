import json
from io import BytesIO
from unittest.mock import Mock

import pytest
from conftest import studio_client
from PIL import Image

from studio import images, lettering


def test_transparent_effects():
    scene, lines = lettering.parse(
        'Room. sfx: “BANG!” BELL: "" Bell: "CLING-CLING!"', []
    )
    assert scene == "Room."
    boxes = lettering.layout(lines)
    assert [b.line.text for b in boxes] == ["BANG!", "", "CLING-CLING!"]
    assert all(b.target is None for b in boxes)
    for box in boxes:
        art = box.lettering
        assert art.mode == "RGBA"
        assert art.getpixel((0, 0))[3] == 0
        assert (255, 204, 33, 255) in art.get_flattened_data()
    assert boxes[1].lettering.width < boxes[2].lettering.width
    assert lettering.overlay(boxes).getpixel((0, 0))[3] == 0


@pytest.mark.parametrize("side", [816, 1024])
def test_effects_editor(tmp_path, monkeypatch, side):
    buf = BytesIO()
    Image.new("RGB", (side, side), "blue").save(buf, "PNG")
    render = Mock(return_value=buf.getvalue())
    monkeypatch.setattr(images, "render", render)
    client = studio_client(tmp_path)

    def post(path, **fields):
        return client.post(path, data=fields, headers={"X-Studio": "1"})

    post("/characters", name="Bang", photo=(BytesIO(buf.getvalue()), "portrait.png"))
    prompt = 'A door opens. BELL: "" Petra says: "Hi" SFX: "Bang!" Caption: "Today"'
    preview = post("/matches", prompt=prompt).json
    assert preview["localSfx"] and preview["names"] == []
    assert (
        post(
            "/generate", prompt=prompt, quality="low" if side == 816 else "high"
        ).status_code
        == 200
    )
    scene = render.call_args.args[1]
    assert "Bang" not in scene and "BELL" not in scene and "SFX" not in scene
    items = post("/gallery/1/preview").json["items"]
    assert [i["label"] for i in items] == ["Caption", "Petra says", "BELL", "SFX"]
    for i in items:
        i["pos"] = i["rect"][:2]
    items[2].update(
        pos=[40, 410], style=dict(color="#00ff00", size=48, rotation=25), text="Ring!"
    )
    items[3].update(pos=[340, 720], style=dict(color="#ff0000", size=76, rotation=0))
    expected = post("/gallery/1/preview", items=json.dumps(items)).json["items"]
    assert post("/gallery/1/save", items=json.dumps(items)).status_code == 200
    client = studio_client(tmp_path)
    assert post("/gallery/1/preview").json["items"] == expected
    assert expected[2]["rect"][:2] == [40, 410] and expected[2]["text"] == "Ring!"
    assert expected[2]["style"] == items[2]["style"]
    saved = Image.open(BytesIO(client.get("/gallery/1").data))
    assert saved.size == (side, side) and saved.getpixel((side - 1, side - 1)) == (
        0,
        0,
        255,
    )
    assert (255, 0, 0) in saved.get_flattened_data()
    assert client.get("/gallery/1/original").data == buf.getvalue()
    items[3]["style"]["size"] = 10000
    assert post("/gallery/1/save", items=json.dumps(items)).status_code == 400
    assert post("/gallery/1/preview").json["items"] == expected
    render.assert_called_once()


@pytest.mark.parametrize(
    "prompt", ['SFX: ""', "BELL: no quotes", 'SFX: "' + "A" * 121 + '"']
)
def test_bad_markers(prompt):
    with pytest.raises(ValueError):
        lettering.layout(lettering.parse(prompt, [])[1])
