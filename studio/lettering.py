"""Parse comic directions and composite lettering locally on a square PNG."""

import base64
import json
import re
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT = next(
    (
        str(p)
        for p in (
            Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        )
        if p.exists()
    ),
    "DejaVuSans-Bold.ttf",
)
MARKER = re.compile(
    r'\b(?:(?:caption|says|thinks|sfx|bell)[ \t]*:|(?:says|thinks)[ \t]*\.(?=[ \t]*["“„]))',
    re.I,
)
QUOTE = re.compile(r'[ \t]*(?:"((?:[^"\\]|\\.)*)"|“([^”]*)”|„([^“]*)“)')
EFFECTS = {"bell", "sfx"}
INK = "#151515"


@dataclass(frozen=True)
class Line:
    who: str
    kind: str
    text: str
    style: dict | None = None

    def record(self):
        fields = [self.who, self.kind, self.text]
        if self.style is not None:
            fields.append(self.style)
        return fields

    @property
    def label(self):
        return f"{self.who} {self.kind}".strip()


def parse(prompt, names):
    scene, lines, _ = parse_with_mentions(prompt, names)
    return scene, lines


def parse_with_mentions(prompt, names):
    """Keep speaker labels in their original order without matching dialogue."""
    parts = []
    mentions = []
    lines = []
    cursor = 0
    while match := MARKER.search(prompt, cursor):
        quote = QUOTE.match(prompt, match.end())
        if not quote:
            raise ValueError(
                "Use double quotes after Caption:, SFX:, BELL:, says: or thinks:."
            )
        text = next(t for t in quote.groups() if t is not None).replace(r"\"", '"')
        kind = match[0][:-1].strip().lower()
        if not text.strip() and kind != "bell":
            raise ValueError("Enter text inside the quotation marks.")
        before = prompt[cursor : match.start()]
        who = ""
        if kind in ("says", "thinks"):
            prefix = before.rstrip()
            who = next(
                (
                    n
                    for n in sorted(names, key=len, reverse=True)
                    if re.search(r"(?<!\w)" + re.escape(n) + r"$", prefix, re.I)
                ),
                "",
            )
            if not who:
                name = re.search(r"[\w'-]+$", prefix)
                if not name:
                    raise ValueError("Give a character name before says: or thinks:.")
                who = name[0]
            before = prefix[: -len(who)]
        mentions.extend((before, who))
        parts.append(before)
        style = (
            {"size": 64 if kind == "bell" else 88, "color": "#ffcc21", "rotation": -10}
            if kind in EFFECTS
            else None
        )
        lines.append(Line(who, kind, text, style))
        cursor = quote.end()
    parts.append(prompt[cursor:])
    mentions.append(prompt[cursor:])
    return " ".join(parts).strip(), lines, "\n".join(mentions)


def fit(text, width, height, start):
    if len(text) > 1500 or width < 40:
        raise ValueError("Too much lettering. Shorten the text or use fewer bubbles.")
    for size in range(start, 15, -2):
        font = ImageFont.truetype(FONT, size)
        rows = []
        for paragraph in text.split("\n"):
            row = ""
            for token in re.findall(r"\S+|[ \t]+", paragraph):
                if font.getlength(row + token) > width and row:
                    rows.append(row.rstrip())
                    row = ""
                if font.getlength(token) > width:
                    for ch in token:
                        if font.getlength(row + ch) > width:
                            rows.append(row)
                            row = ""
                        row += ch
                else:
                    row += token
            rows.append(row.rstrip())
        wrapped = "\n".join(rows)
        bounds = ImageDraw.Draw(Image.new("L", (1, 1))).multiline_textbbox(
            (0, 0), wrapped, font=font, align="center", spacing=5
        )
        if bounds[2] - bounds[0] <= width and bounds[3] - bounds[1] <= height:
            return font, wrapped, bounds
    raise ValueError("Too much lettering. Shorten the text or use fewer bubbles.")


@dataclass
class Box:
    line: Line
    rect: tuple
    lettering: tuple | Image.Image
    target: tuple | None = None


def ringing_bell(size, color):
    """Draw the bell independently of platform emoji fonts."""
    art = Image.new("RGBA", (400, 300))
    draw = ImageDraw.Draw(art)
    for start, end in ((145, 215), (-35, 35)):
        for radius in (133, 173):
            for width, ink in ((28, "white"), (17, INK)):
                draw.arc(
                    (200 - radius, 136 - radius, 200 + radius, 136 + radius),
                    start,
                    end,
                    fill=ink,
                    width=width,
                )
    for radius, ink in ((35, "white"), (29, INK), (18, color)):
        draw.circle((200, 246), radius, fill=ink)
    draw.circle((200, 45), 32, fill="white")
    draw.circle((200, 45), 25, fill=color, outline=INK, width=11)
    body = [(104, 223), (104, 211), (119, 191), (127, 168), (133, 105)]
    body.extend([(136, 92), (146, 75), (160, 62), (176, 54), (200, 50)])
    body.extend([(400 - x, y) for x, y in reversed(body[:-1])])
    for width, ink in ((26, "white"), (14, INK)):
        draw.line(body + [body[0]], fill=ink, width=width, joint="curve")
    draw.polygon(body, fill=color, outline=INK, width=7)
    draw.rounded_rectangle(
        (97, 208, 303, 239), radius=14, fill=color, outline=INK, width=10
    )
    draw.arc((149, 73, 251, 177), 185, 245, fill="white", width=12)
    return art.resize((size * 4, size * 3), Image.Resampling.LANCZOS)


def sound_effect(line):
    """Paint only the glyphs, with a dark outline and a white outer edge."""
    style = line.style
    if not isinstance(style, dict) or set(style) != {"size", "color", "rotation"}:
        raise ValueError("Invalid sound effect settings.")
    size, color, angle = style["size"], style["color"], style["rotation"]
    if (
        type(size) is not int
        or not 24 <= size <= 180
        or type(angle) is not int
        or not -180 <= angle <= 180
        or not isinstance(color, str)
        or not re.fullmatch(r"#[0-9a-fA-F]{6}", color)
    ):
        raise ValueError("Invalid sound effect size, colour or rotation.")
    if len(line.text) > 120 or len(line.text.splitlines()) > 5:
        raise ValueError(
            "Use a shorter sound effect (up to 120 characters and five lines)."
        )
    font = ImageFont.truetype(FONT, size)
    stroke = max(2, round(size * 0.055))
    edge = stroke + max(2, round(size * 0.025))
    params = dict(font=font, align="center", spacing=2 * edge)
    left, top, right, bottom = ImageDraw.Draw(
        Image.new("L", (1, 1))
    ).multiline_textbbox((0, 0), line.text, **params)
    pad = edge + 3
    if right - left + 2 * pad > 1024 or bottom - top + 2 * pad > 1024:
        raise ValueError("Reduce the sound effect size or split the text across lines.")
    art = Image.new("RGBA", (right - left + 2 * pad, bottom - top + 2 * pad))
    draw = ImageDraw.Draw(art)
    for width, outline in ((edge, "white"), (stroke, INK)):
        draw.multiline_text(
            (pad - left, pad - top),
            line.text,
            fill=color,
            stroke_fill=outline,
            stroke_width=width,
            **params,
        )
    if line.kind == "bell":
        bell = ringing_bell(size, color)
        if line.text.strip():
            combined = Image.new(
                "RGBA", (max(bell.width, art.width), bell.height + art.height)
            )
            combined.alpha_composite(bell, ((combined.width - bell.width) // 2, 0))
            combined.alpha_composite(
                art, ((combined.width - art.width) // 2, bell.height)
            )
            art = combined
        else:
            art = bell
    art = art.rotate(-angle, expand=True, resample=Image.Resampling.BICUBIC)
    if not art.getbbox():
        raise ValueError("Enter visible sound effect text.")
    art = art.crop(art.getbbox())
    if max(art.size) > 1024:
        raise ValueError("Reduce the sound effect size or rotation.")
    return art


def layout(lines):
    boxes = []
    top = 0
    for line in lines:
        if line.kind == "caption":
            letters = fit(line.text, 944, 132, 34)
            left, t, r, b = letters[2]
            rect = (0, top, r - left + 48, top + b - t + 32)
            boxes.append(Box(line, rect, letters))
            top = rect[3] + 5
    if top > 190:
        raise ValueError("Shorten the captions to leave space for the scene.")
    bubbles = [line for line in lines if line.who]
    people = list(dict.fromkeys(line.who for line in bubbles))
    for i, line in enumerate(bubbles):
        cell = 1024 / len(bubbles)
        center = round((i + 0.5) * cell)
        letters = fit(line.text, min(650, int(cell) - 90), 310 - top, 32)
        left, t, r, b = letters[2]
        half = max(58, (r - left + 68) // 2)
        y = top + 26
        rect = (center - half, y, center + half, y + b - t + 56)
        x = round(1024 * (people.index(line.who) + 0.5) / len(people))
        boxes.append(Box(line, rect, letters, (x, 505 if line.kind == "says" else 436)))
    effects = [line for line in lines if line.kind in EFFECTS]
    if len(effects) > 12:
        raise ValueError("Use at most twelve sound effects per scene.")
    for i, line in enumerate(effects):
        art = sound_effect(line)
        x = (1024 - art.width) // 2
        y = round(1024 * (i + 1) / (len(effects) + 1) - art.height / 2)
        y = max(0, min(y, 1024 - art.height))
        boxes.append(Box(line, (x, y, x + art.width - 1, y + art.height - 1), art))
    return boxes


def instruction(scene, boxes):
    if not boxes:
        return scene
    directions = [
        "Fill the entire frame with one continuous photograph. Extend the natural "
        "background and scene detail all the way to the top edge. Do not reserve "
        "space for lettering or add text, borders, panels or speech bubbles."
    ]
    for box in boxes:
        if box.target:
            directions.append(
                f"Place {box.line.who}'s face at {round(box.target[0] / 10.24)}% from left, 48% from top, clearly visible."
            )
    return scene + "\n" + " ".join(directions)


def cloud(draw, rect):
    x, y, r, b = rect
    # Outline the union of the scallops so the interior stays clear.
    lobes = []
    for start, end, low, high, vertical in ((x, r, y, b, False), (y, b, x, r, True)):
        count = max(1, round((end - start) / 54))
        step = (end - start) / count
        for n in range(count):
            mid = start + (n + 0.5) * step
            for edge in (low + 24, high - 24):
                lobes.append(((edge, mid) if vertical else (mid, edge), step * 0.64))
    for inset, color in ((0, INK), (4, "white")):
        draw.rounded_rectangle(
            (x + inset, y + inset, r - inset, b - inset), radius=32, fill=color
        )
        for center, radius in lobes:
            draw.circle(center, radius - inset, fill=color)


def position(box, point):
    x, y, r, b = box.rect
    width, height = r - x, b - y
    pad = 18 if box.line.kind == "thinks" else 0
    left = min(max(point[0], pad), 1023 - width - pad)
    top = min(max(point[1], pad), 1023 - height - pad)
    box.rect = (left, top, left + width, top + height)


def pointer(draw, box):
    x, y, r, b = box.rect
    tx, ty = box.target
    cx, cy = (x + r) / 2, (y + b) / 2
    dx, dy = tx - cx, ty - cy
    horizontal = abs(dx) * (b - y) > abs(dy) * (r - x)
    if x <= tx <= r and y <= ty <= b:
        return
    # Attach to the edge facing the target, away from the rounded corners.
    if horizontal:
        sx, sy = (r if dx > 0 else x), cy
        px, py = 0, 18
    else:
        sx, sy = cx, (b if dy > 0 else y)
        px, py = 18, 0
    if box.line.kind == "says":
        a = (sx - px, sy - py)
        c = (sx + px, sy + py)
        draw.polygon([a, (tx, ty), c], fill="white", outline=INK, width=4)
    else:
        for fraction, radius in ((0.22, 14), (0.55, 10), (0.86, 6)):
            draw.circle(
                (sx + (tx - sx) * fraction, sy + (ty - sy) * fraction),
                radius,
                fill="white",
                outline=INK,
                width=3,
            )


def overlay(boxes):
    layer = Image.new("RGBA", (1024, 1024))
    draw = ImageDraw.Draw(layer)
    for box in boxes:
        if not box.target:
            continue
        pointer(draw, box)
    for box in boxes:
        x, y, r, b = box.rect
        cx = (x + r) // 2
        if box.line.kind in EFFECTS:
            layer.alpha_composite(box.lettering, (x, y))
            continue
        if box.line.kind == "caption":
            draw.rectangle(box.rect, fill="#ffdf36", outline=INK, width=4)
        elif box.line.kind == "thinks":
            cloud(draw, box.rect)
        else:
            draw.rounded_rectangle(
                box.rect,
                radius=min(54, (b - y) // 2),
                fill="white",
                outline=INK,
                width=4,
            )
        font, wrapped, (left, upper, right, lower) = box.lettering
        draw.multiline_text(
            (cx - (left + right) / 2, (y + b - upper - lower) / 2),
            wrapped,
            font=font,
            fill=INK,
            align="center",
            spacing=5,
        )
    return layer


def compose(data, boxes):
    if not boxes:
        return data
    with Image.open(BytesIO(data)) as source:
        image = source.convert("RGB")
    layer = overlay(boxes)
    if image.size != layer.size:
        layer = layer.resize(image.size, Image.Resampling.LANCZOS)
    image.paste(layer, mask=layer)
    output = BytesIO()
    image.save(output, "PNG")
    return output.getvalue()


def edited_boxes(row, raw):
    lines = [Line(*line) for line in json.loads(row["directions"])]
    lines.sort(key=lambda line: (line.kind in EFFECTS, bool(line.who)))
    if raw is None:
        boxes = layout(lines)
        targets = iter(json.loads(row["targets"]))
        for box in boxes:
            if box.target:
                box.target = tuple(next(targets))
        if row["positions"]:
            for box, pos in zip(boxes, json.loads(row["positions"]), strict=True):
                position(box, pos)
        return boxes

    items = json.loads(raw)
    if not isinstance(items, list) or len(items) != len(lines):
        raise ValueError("Invalid lettering count.")

    def point(value):
        if (
            not isinstance(value, list)
            or len(value) != 2
            or any(type(v) is not int or not 0 <= v < 1024 for v in value)
        ):
            raise ValueError("Invalid coordinates.")
        return tuple(value)

    updated = []
    for line, item in zip(lines, items, strict=True):
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("text"), str)
            or (line.kind != "bell" and not item["text"].strip())
        ):
            raise ValueError("Enter text for each item except optional bell text.")
        style = item.get("style", line.style) if line.kind in EFFECTS else None
        updated.append(Line(line.who, line.kind, item["text"], style))
    boxes = layout(updated)
    for box, item in zip(boxes, items, strict=True):
        position(box, point(item.get("pos")))
        if box.target:
            box.target = point(item.get("target"))
    return boxes


def preview(boxes):
    buf = BytesIO()
    overlay(boxes).save(buf, "PNG", compress_level=1)
    return {
        "layer": base64.b64encode(buf.getvalue()).decode(),
        "items": [
            dict(
                label=b.line.kind.upper()
                if b.line.kind in EFFECTS
                else (b.line.label if b.target else "Caption"),
                style=b.line.style,
                rect=b.rect,
                target=b.target,
                text=b.line.text,
            )
            for b in boxes
        ],
    }
