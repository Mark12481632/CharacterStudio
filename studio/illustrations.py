"""Local artwork storage and explicit, per-panel image decisions."""

import json
import os
import re
from uuid import uuid4

from . import images, lettering, profiles

STYLES = {
    "graphic": "Realistic graphic novel, expressive brush inks, natural proportions, fine hatching, muted teal shadows and amber light.",
    "photo": "Photorealistic photograph, natural skin texture and coherent lighting.",
    "manga": "Black and white manga, expressive ink and fine screentones.",
    "watercolour": "Watercolour on textured paper with delicate ink outlines.",
}


def initialise(db):
    db.execute("""CREATE TABLE IF NOT EXISTS story_art(
        id TEXT PRIMARY KEY, story TEXT NOT NULL REFERENCES stories(id) ON DELETE CASCADE,
        png BLOB NOT NULL)""")
    db.execute("CREATE INDEX IF NOT EXISTS art_by_story ON story_art(story)")


def versions(story):
    return {
        v["id"]: panel
        for ch in story["chapters"]
        for panel in ch.get("board", [])
        for v in panel.get("versions", [])
    }


def prune(db, ident, story):
    retained = versions(story)
    unused = [
        (ident, row[0])
        for row in db.execute("SELECT id FROM story_art WHERE story=?", (ident,))
        if row[0] not in retained
    ]
    db.executemany("DELETE FROM story_art WHERE story=? AND id=?", unused)


def dialogue_line(line, characters):
    match = re.fullmatch(r"(.+?)\s+(says|thinks)\s*[.:]\s*(.+)", line, re.I)
    kind = "says"
    if match:
        name, kind, words = match.groups()
    else:
        name, sep, words = line.partition(":")
        if not sep or not name.strip() or len(name) > 80:
            name, words = (characters or ["Speaker"])[0], line
    words = words.strip()
    if (words[:1], words[-1:]) in [(chr(34), chr(34)), ("“", "”"), ("„", "“")]:
        words = words[1:-1].strip()
    if not words:
        raise ValueError("Enter words for each speech or thought bubble.")
    return lettering.Line(name.strip(), kind.lower(), words)


def boxes(panel, version=None):
    lines = []
    if panel["caption"].strip():
        lines.append(lettering.Line("", "caption", panel["caption"].strip()))
    lines.extend(
        dialogue_line(line.strip(), panel["characters"])
        for line in panel["dialogue"].splitlines()
        if line.strip()
    )
    result = lettering.layout(lines)
    if version:
        saved = version.get("placements", {})
        for key, box in keyed(result):
            if key in saved:
                lettering.position(box, saved[key]["pos"])
                if box.target:
                    box.target = tuple(saved[key]["target"])
    return result


def keyed(layout):
    counts = {}
    for box in layout:
        name = box.line.who.casefold()
        counts[name] = counts.get(name, 0) + 1
        yield f"{name}/{counts[name]}", box


def reposition(panel, version, raw):
    layout = boxes(panel, version)
    if not layout:
        raise ValueError("Add dialogue or a caption and save the storyboard first.")
    if raw is None:
        return layout
    updated = lettering.edited_boxes(
        {"directions": json.dumps([b.line.record() for b in layout])}, raw
    )
    # During preview this changes only the request-local copy of the panel.
    dialogue = panel["dialogue"].splitlines(keepends=True)
    indices = iter(i for i, line in enumerate(dialogue) if line.strip())
    changed = False
    for old, new in zip(layout, updated, strict=True):
        index = next(indices) if old.line.who else None
        if old.line.text == new.line.text:
            continue
        changed = True
        text = new.line.text.strip()
        if index is None:
            panel["caption"] = text
            continue
        if len(text.splitlines()) != 1:
            raise ValueError("Use one line per bubble. Text wraps automatically.")
        # Retain the original speaker, directive, punctuation and quotes.
        prefix, _, suffix = dialogue[index].rpartition(old.line.text)
        candidate = prefix + text + suffix
        expected = lettering.Line(old.line.who, old.line.kind, text)
        if dialogue_line(candidate.strip(), panel["characters"]) != expected:
            candidate = f'{old.line.who} {old.line.kind}: "{text}"\n'
        dialogue[index] = candidate
    if changed:
        panel["dialogue"] = "".join(dialogue)
        if len(panel["dialogue"]) > 8000:
            raise ValueError("Shorten the dialogue to 8,000 characters or fewer.")
        panel["approved"] = False
        for image in panel["versions"]:
            if image["state"] == "accepted":
                image["state"] = "available"
    return updated


def restructure(panels, index, action, data):
    panel = panels[index]
    if action == "delete-panel":
        if len(panels) == 1 or data.get("confirm") is not True:
            raise ValueError("Confirm deletion and keep at least one panel.")
        panels.pop(index)
        if index < len(panels):
            panels[index]["source"] = panel["source"] + panels[index]["source"]
        else:
            panels[-1]["source"] += panel["source"]
        return
    # Additional shots share a passage without duplicating chapter coverage.
    extra = dict(
        source="",
        excerpt=panel["source"] or panel.get("excerpt", ""),
        characters=panel["characters"],
        portraits=panel["portraits"],
        approved=False,
        description="",
        dialogue="",
        caption="",
    )
    if action == "duplicate":
        for key in ("description", "dialogue", "caption"):
            extra[key] = panel[key]
    panels.insert(index if action == "before" else index + 1, extra)


def decision(panel, data):
    version = next(
        (v for v in panel.get("versions", []) if v["id"] == data.get("version")), None
    )
    if not version:
        raise ValueError("Choose an illustration belonging to this panel.")
    if data["action"] == "accept-image":
        if not panel["approved"]:
            raise ValueError("Approve and save this panel first.")
        for old in panel["versions"]:
            if old["state"] == "accepted":
                old["state"] = "available"
        version["state"] = "accepted"
    else:
        version["state"] = "rejected"


def generate(db, panel, people, data):
    quality = data.get("quality")
    style = data.get("style")
    if (
        not panel["approved"]
        or data.get("paid") is not True
        or quality not in ("low", "high")
        or not isinstance(style, str)
        or style not in STYLES
    ):
        raise ValueError("Approve the panel and confirm the generation cost first.")
    if panel.get("versions") and data.get("regenerate") is not True:
        raise ValueError(
            "An image already exists. Choose Regenerate for another version."
        )
    layout = boxes(panel)
    refs = {}
    mapped = {p["name"].casefold(): p for p in people}
    for name in panel["characters"]:
        person = mapped.get(name.casefold())
        if not person:
            continue
        selected = panel["portraits"].get(person["id"])
        if selected is None and not person["refs"]:
            continue
        if selected not in person["options"]:
            raise ValueError("Review missing or changed portraits before generating.")
        row = db.execute(
            "SELECT photo FROM characters WHERE id=?", (selected,)
        ).fetchone()
        if not row:
            raise ValueError("A reference was removed. Refresh the storyboard.")
        refs[name] = row[0]
    if len(refs) != len(panel["portraits"]):
        raise ValueError("Character mappings changed. Review and save this panel.")
    scene = panel["description"]
    scene += profiles.directions(panel["characters"], people)
    scene += "\nUse references for identity. Follow the scene description for clothing, actions and setting. One continuous scene, no lettering, borders or speech bubbles."
    prompt = lettering.instruction(scene, layout).replace(
        "one continuous photograph", "one continuous scene"
    )
    png = images.render(
        os.getenv("OPENAI_API_KEY"),
        prompt,
        "auto",
        refs,
        quality=quality,
        style=STYLES[style],
    )
    version = dict(
        id=uuid4().hex,
        quality=quality,
        style=style,
        state="available",
        description=panel["description"],
    )
    panel.setdefault("versions", []).append(version)
    return version["id"], png
