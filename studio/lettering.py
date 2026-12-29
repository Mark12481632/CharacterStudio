"""Parse comic directions and composite lettering locally on a square PNG."""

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
MARKER = re.compile(r"\b(?:caption|says|thinks)[ \t]*:", re.I)
QUOTE = re.compile(r'[ \t]*(?:"((?:[^"\\]|\\.)*)"|“([^”]*)”|„([^“]*)“)')
INK = "#151515"


@dataclass(frozen=True)
class Line:
    who: str
    kind: str
    text: str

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
            raise ValueError("Use double quotes after Caption:, says: or thinks:.")
        text = next(t for t in quote.groups() if t is not None).replace(r"\"", '"')
        if not text.strip():
            raise ValueError("Enter text inside the quotation marks.")
        kind = match[0].split(":")[0].strip().lower()
        before = prompt[cursor : match.start()]
        who = ""
        if kind != "caption":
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
        lines.append(Line(who, kind, text))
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
    lettering: tuple
    target: tuple | None = None


def layout(lines):
    boxes = []
    top = 0
    for line in lines:
        if not line.who:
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
    lines.sort(key=lambda line: bool(line.who))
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
            or not item["text"].strip()
        ):
            raise ValueError("Enter text for every caption and bubble.")
        updated.append(Line(line.who, line.kind, item["text"]))
    boxes = layout(updated)
    for box, item in zip(boxes, items, strict=True):
        position(box, point(item.get("pos")))
        if box.target:
            box.target = point(item.get("target"))
    return boxes
