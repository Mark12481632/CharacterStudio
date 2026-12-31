"""Story-local names linked to portraits in the current account's library."""

import json
import os
import re
from contextlib import closing
from uuid import uuid4

from flask import Blueprint, Response, abort, render_template, request

from . import images, profiles

LIMIT = 100


def unique_name(db, name):
    if not re.fullmatch(r"[\w][\w '-]{0,39}", name):
        raise ValueError(
            "Use a name of 1–40 letters, numbers, spaces, apostrophes, underscores or hyphens."
        )
    names = [r[0].casefold() for r in db.execute("SELECT name FROM characters")]
    if len(names) >= LIMIT:
        raise ValueError(
            f"Library full. Remove a portrait to add another (limit {LIMIT})."
        )
    if name.casefold() in names:
        raise ValueError("Use a unique name for each portrait.")


def read(db, ident, revision=None):
    if not db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='stories'"
    ).fetchone():
        abort(404)
    row = db.execute(
        "SELECT document,revision FROM stories WHERE id=?", (ident,)
    ).fetchone()
    if not row:
        abort(404)
    if revision is not None and str(row["revision"]) != revision:
        raise ValueError("Story changed. Reload before continuing.")
    return json.loads(row["document"]), row["revision"]


def choices(db, story):
    available = dict(
        db.execute("SELECT id,name FROM characters ORDER BY name COLLATE NOCASE")
    )
    people = []
    for person in story.get("cast", []):
        refs = [i for i in person["refs"] if i in available]
        people.append(
            dict(person, options=refs, missing=len(refs) != len(person["refs"]))
        )
    return people, available


def scene_cast(db, form):
    if not form.get("story"):
        return dict(db.execute("SELECT name,id FROM characters"))
    story, _ = read(db, form["story"], form.get("story_revision", ""))
    people, _ = choices(db, story)
    result = {}
    for person in people:
        choice = form.get("ref_" + person["id"], "")
        if choice and choice not in {str(i) for i in person["options"]}:
            raise ValueError("Portrait unavailable. Review the story’s characters.")
        result[person["name"]] = int(choice) if choice else None
    return result


def routes(connect, busy):
    bp = Blueprint("cast", __name__, url_prefix="/stories/<ident>/characters")

    @bp.get("")
    def editor(ident):
        with closing(connect()) as db:
            story, revision = read(db, ident)
            people, photos = choices(db, story)
        selected = next(
            (p for p in people if p["id"] == request.args.get("person")), None
        )
        return render_template(
            "cast.html",
            ident=ident,
            story=story,
            revision=revision,
            people=people,
            photos=photos,
            person=selected,
            profile_fields=profiles.FIELDS,
            limit=LIMIT,
            ready=bool(os.getenv("OPENAI_API_KEY")),
        )

    @bp.post("/preview")
    def preview(ident):
        description = request.form.get("description", "").strip()
        details = profiles.parse(request.form)
        if (
            (not description and not details)
            or len(description) > 2000
            or request.form.get("approve") != "yes"
        ):
            raise ValueError("Describe the appearance and approve one paid image.")
        if not busy.acquire(blocking=False):
            return {"error": "Another generation is running."}, 409
        try:
            with closing(connect()) as db:
                read(db, ident, request.form.get("revision", ""))
                unique_name(db, request.form.get("portrait", "").strip())
            photo = images.render(
                os.getenv("OPENAI_API_KEY"),
                "Single character reference portrait, head and shoulders, neutral background, natural lighting. No text. "
                + profiles.describe(dict(description=description, **details)),
                "auto",
                {},
                quality="low",
            )
            return Response(photo, mimetype="image/png")
        finally:
            busy.release()

    @bp.post("")
    def save(ident):
        form = request.form
        key = form.get("person", "")
        with closing(connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            story, revision = read(db, ident, form.get("revision", ""))
            people = story.setdefault("cast", [])
            person = next((p for p in people if p["id"] == key), None)
            if key and not person:
                raise ValueError("Unknown character.")
            if form.get("action") == "remove":
                if not person:
                    raise ValueError("Choose a character.")
                people.remove(person)
                key = ""
            else:
                name = form.get("name", "").strip()
                description = form.get("description", "").strip()
                if (
                    not re.fullmatch(r"[\w][\w '-]{0,79}", name)
                    or len(description) > 2000
                ):
                    raise ValueError("Check the character name and description.")
                if any(
                    p["name"].casefold() == name.casefold() and p is not person
                    for p in people
                ):
                    raise ValueError("That story name is already in use.")
                available = {str(r[0]) for r in db.execute("SELECT id FROM characters")}
                picks = list(dict.fromkeys(form.getlist("ref")))
                if not set(picks) <= available:
                    raise ValueError("Portrait removed. Reload the library.")
                refs = [int(i) for i in picks]
                default = form.get("default", "")
                if default in picks:
                    refs.remove(int(default))
                    refs.insert(0, int(default))
                if "generated" in request.files:
                    title = form.get("portrait", "").strip()
                    unique_name(db, title)
                    photo = images.normalize(request.files["generated"])
                    refs.insert(
                        0,
                        db.execute(
                            "INSERT INTO characters(name,photo) VALUES(?,?)",
                            (title, photo),
                        ).lastrowid,
                    )
                if not person:
                    key = uuid4().hex
                    person = {"id": key}
                    people.append(person)
                details = profiles.parse(form, person)
                for field in profiles.FIELDS:
                    person.pop(field, None)
                person.update(**details, name=name, description=description, refs=refs)
            db.execute(
                "UPDATE stories SET document=?,revision=revision+1,modified=CURRENT_TIMESTAMP WHERE id=? AND revision=?",
                (json.dumps(story), ident, revision),
            )
        return {"person": key}

    return bp
