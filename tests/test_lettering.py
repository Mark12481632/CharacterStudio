from io import BytesIO
from unittest.mock import Mock

import pytest
from PIL import Image

from studio import create_app, images, lettering

PROMPT = """A café in Zürich.
Caption: "Am nächsten Morgen…"
Petra says: "The speech tect is here."
Mark thinks: “Where is Sue?”"""
HEADERS = {"X-Studio": "1"}


def blank():
    buf = BytesIO()
    Image.new("RGB", (1024, 1024), "#879796").save(buf, "PNG")
    return buf.getvalue()


def test_lettering():
    scene, lines = lettering.parse(PROMPT, ["Petra", "Mark", "Sue"])
    assert scene == "A café in Zürich."
    assert [(line.who, line.kind, line.text) for line in lines] == [
        ("", "caption", "Am nächsten Morgen…"),
        ("Petra", "says", "The speech tect is here."),
        ("Mark", "thinks", "Where is Sue?"),
    ]
    boxes = lettering.layout(lines)
    assert [" ".join(box.lettering[1].split()) for box in boxes] == [
        line.text for line in lines
    ]
    image = Image.open(BytesIO(lettering.compose(blank(), boxes)))
    assert image.getpixel((8, 8)) == (255, 223, 54)
    for box in boxes:
        x, y, r, b = box.rect
        colors = image.crop((x + 15, y + 12, r - 15, b - 12)).getcolors(1000)
        palette = dict((color, n) for n, color in colors)
        assert palette[(21, 21, 21)] > 20
        if box.target:
            assert palette[(255, 255, 255)] > 200
    assert image.getpixel((256, 280)) == (255, 255, 255)
    bottom = boxes[-1].rect[3]
    for fraction in (0.22, 0.55, 0.86):
        assert image.getpixel((768, round(bottom + (436 - bottom) * fraction))) == (
            255,
            255,
            255,
        )
    assert image.getpixel((768, round(bottom + (436 - bottom) * 0.4))) == (
        135,
        151,
        150,
    )


def test_plain_and_wrapping():
    data = blank()
    assert lettering.compose(data, []) is data
    assert lettering.instruction("No changes", []) == "No changes"
    scene, lines = lettering.parse(
        'Morning. Ann Lee says: "Hello!" Ann Lee thinks: „Sehr schön!“',
        ["Ann Lee", "Lee"],
    )
    assert scene == "Morning."
    assert [line.who for line in lines] == ["Ann Lee", "Ann Lee"]
    assert lines[-1].text == "Sehr schön!"
    assert lettering.parse(r'Caption: "A \"quote\"."', [])[1][0].text == 'A "quote".'
    text = "Longer text " * 12
    _, wrapped, _ = lettering.fit(text, 340, 260, 32)
    assert "\n" in wrapped and wrapped.split() == text.split()


def test_local_composition_and_aim(tmp_path, monkeypatch):
    data = blank()
    render = Mock(return_value=data)
    monkeypatch.setattr(images, "render", render)
    app = create_app(tmp_path)
    client = app.test_client()

    def post(path, **fields):
        return client.post(path, data=fields, headers=HEADERS)

    for name in ["Petra", "Mark", "Sue"]:
        assert (
            post("/characters", name=name, photo=(BytesIO(data), "a.png")).status_code
            == 200
        )
    assert post("/matches", prompt=PROMPT).json["names"] == ["Petra", "Mark"]
    assert post("/generate", prompt=PROMPT).status_code == 200
    _, scene, _, refs = render.call_args.args
    assert list(refs) == ["Petra", "Mark"]
    assert "A café" in scene and "Petra" in scene and "Mark" in scene
    assert all(t not in scene for t in ["Morgen", "tect", "Sue", "Where"])
    assert b"Edit Text &amp; Bubbles" in client.get("/").data
    first = client.get("/gallery/1").data
    assert first != data
    assert post("/gallery/1/aim", index=0, x=60, y=0).status_code == 400
    assert post("/gallery/1/aim", index=0, x=160, y=570).status_code == 200
    updated = create_app(tmp_path).test_client().get("/gallery/1").data
    assert updated != first
    assert Image.open(BytesIO(updated)).getpixel((256, 280)) == (135, 151, 150)
    assert post("/gallery/1/delete", album=1, permanent=1).status_code == 200
    assert post("/gallery/1/aim", index=0, x=160, y=570).status_code == 404
    render.assert_called_once()


@pytest.mark.parametrize(
    "prompt",
    [
        'Caption: "unfinished',
        'Petra thinks: ""',
        'says: "Hello"',
        'Mark says: "' + "x" * 1700 + '"',
    ],
)
def test_invalid_before_generation(prompt, tmp_path, monkeypatch):
    render = Mock()
    monkeypatch.setattr(images, "render", render)
    response = (
        create_app(tmp_path)
        .test_client()
        .post("/generate", data={"prompt": prompt}, headers=HEADERS)
    )
    assert response.status_code == 400
    render.assert_not_called()


def test_background_continues_behind_lettering():
    scene = "A detailed forest."
    prompts = []
    for text in ("Hello!", "A longer message. " * 12):
        _, lines = lettering.parse(f'Petra thinks: "{text}"', [])
        prompts.append(lettering.instruction(scene, lettering.layout(lines)))
    assert prompts[0] == prompts[1]
    assert "top edge" in prompts[0] and "Keep the top" not in prompts[0]

    _, lines = lettering.parse('Caption: "Hello!"', [])
    boxes = lettering.layout(lines)
    source = Image.linear_gradient("L").resize((1024, 1024)).convert("RGB")
    buf = BytesIO()
    source.save(buf, "PNG")
    result = Image.open(BytesIO(lettering.compose(buf.getvalue(), boxes)))
    right = boxes[0].rect[2] + 1
    region = (right, 0, 1024, 1024)
    assert result.crop(region).tobytes() == source.crop(region).tobytes()
