import json
from contextlib import closing, contextmanager
from uuid import uuid4

from flask import Blueprint, Response, abort, render_template, request

from . import cast, illustrations, lettering, stories, storyboard


def payload():
    data = request.get_json()
    if not isinstance(data, dict) or not isinstance(data.get("action", ""), str):
        raise ValueError("Invalid request.")
    return data


def routes(connect, busy):
    bp = Blueprint("stories", __name__, url_prefix="/stories")

    @contextmanager
    def library():
        with closing(connect()) as db, db:
            # Existing accounts also get the table on first visit.
            db.execute("""CREATE TABLE IF NOT EXISTS stories(
                id TEXT PRIMARY KEY, revision INTEGER DEFAULT 1,
                created TEXT DEFAULT CURRENT_TIMESTAMP,
                modified TEXT DEFAULT CURRENT_TIMESTAMP,
                archived INTEGER DEFAULT 0, document TEXT NOT NULL)""")
            illustrations.initialise(db)
            yield db

    def read(ident):
        with library() as db:
            row = db.execute("SELECT * FROM stories WHERE id=?", (ident,)).fetchone()
            if not row:
                abort(404)
            return json.loads(row["document"]), row["revision"], row["archived"]

    @bp.get("")
    def index():
        books = []
        with library() as db:
            for row in db.execute(
                "SELECT * FROM stories ORDER BY modified DESC,rowid DESC"
            ):
                story = json.loads(row["document"])
                books.append(
                    dict(
                        id=row["id"],
                        revision=row["revision"],
                        created=row["created"],
                        modified=row["modified"],
                        archived=row["archived"],
                        title=story["title"],
                        premise=story["premise"],
                        genres=story["genres"],
                        stage=stories.stage(story),
                        count=len(story["chapters"]),
                        turns=len(story["history"]),
                    )
                )
        return render_template("stories.html", books=books)

    @bp.post("")
    def new():
        story = stories.create(payload())
        ident = uuid4().hex
        with library() as db:
            db.execute(
                "INSERT INTO stories(id,document) VALUES(?,?)",
                (ident, json.dumps(story)),
            )
        return {"id": ident}, 201

    @bp.get("/<ident>")
    def workspace(ident):
        story, revision, archived = read(ident)
        return render_template(
            "story.html", story=story, revision=revision, archived=archived
        )

    @bp.get("/<ident>/art/<version>")
    def art(ident, version):
        story, _, _ = read(ident)
        panel = illustrations.versions(story).get(version)
        if panel is None:
            abort(404)
        with library() as db:
            row = db.execute(
                "SELECT png FROM story_art WHERE story=? AND id=?", (ident, version)
            ).fetchone()
        if row is None:
            abort(404)
        png = row[0]
        if request.args.get("clean") != "1":
            item = next(v for v in panel["versions"] if v["id"] == version)
            png = lettering.compose(png, illustrations.boxes(panel, item))
        return Response(png, mimetype="image/png")

    @bp.post("/<ident>/art/<version>/<operation>")
    def place(ident, version, operation):
        if operation not in ("preview", "save"):
            abort(404)
        story, revision, _ = read(ident)
        panel = illustrations.versions(story).get(version)
        if panel is None:
            abort(404)
        if request.form.get("revision") != str(revision):
            return conflict()
        item = next(v for v in panel["versions"] if v["id"] == version)
        raw = request.form.get("items")
        layout = illustrations.reposition(panel, item, raw)
        if operation == "preview":
            return lettering.preview(layout)
        if raw is None:
            raise ValueError("Missing placement data.")
        chapter = next(
            ch
            for ch in story["chapters"]
            if any(p is panel for p in ch.get("board", []))
        )
        if storyboard.outdated(chapter):
            raise ValueError("The chapter has changed. Review its storyboard first.")
        item["placements"] = {
            key: dict(pos=b.rect[:2], target=b.target)
            for key, b in illustrations.keyed(layout)
        }
        result = persist(ident, revision, story, chapter)
        if isinstance(result, dict):
            result["lettering"] = {
                key: panel[key] for key in ("dialogue", "caption", "approved")
            }
        return result

    @bp.route("/<ident>/storyboard", methods=["GET", "POST"])
    def board(ident):
        story, revision, _ = read(ident)
        data = payload() if request.method == "POST" else None
        selected = request.args.get("chapter") if data is None else data.get("chapter")
        chapters = story["chapters"]
        if data is None and not selected:
            selected = chapters[0]["id"]
        chapter = next((ch for ch in chapters if ch["id"] == selected), None)
        if not chapter:
            abort(404)
        with library() as db:
            people, photos = cast.choices(db, story)
        if data is None:
            return render_template(
                "storyboard.html",
                story=story,
                chapter=chapter,
                ident=ident,
                revision=revision,
                people=people,
                photos=photos,
                outdated=storyboard.outdated(chapter),
                placement_editor=True,
            )
        if data.get("revision") != revision:
            return conflict()
        if not story["confirmed"]:
            raise ValueError("Confirm the story brief before storyboarding.")
        action = data.get("action")
        if action == "propose":
            if chapter.get("board") and data.get("replace") is not True:
                raise ValueError("Confirm replacement of the existing storyboard.")
            panels = storyboard.propose(story, chapter, people)
        elif data.get("action") == "save":
            panels = storyboard.save(chapter, people, data.get("panels"))
            for panel in panels:
                if panel.get("versions"):
                    illustrations.boxes(panel)
        else:
            panels = chapter.get("board", [])
            index = data.get("index")
            if (
                storyboard.outdated(chapter)
                or type(index) is not int
                or not 0 <= index < len(panels)
            ):
                raise ValueError("Choose a current panel.")
            panel = panels[index]
            if action in ("before", "after", "duplicate", "delete-panel"):
                illustrations.restructure(panels, index, action, data)
            elif action in ("accept-image", "reject-image"):
                illustrations.decision(panel, data)
            elif action == "generate":
                if not busy.acquire(blocking=False):
                    return {"error": "Another generation is running."}, 409
                try:
                    with library() as db:
                        active = db.execute(
                            "SELECT revision FROM stories WHERE id=?", (ident,)
                        ).fetchone()
                        if not active or active[0] != revision:
                            return conflict()
                        generated = illustrations.generate(db, panel, people, data)
                        return persist(ident, revision, story, chapter, generated)
                finally:
                    busy.release()
            else:
                raise ValueError("Choose a storyboard action.")
        chapter["board"] = panels
        return persist(ident, revision, story, chapter)

    def persist(ident, revision, story, chapter, generated=None):
        with library() as db:
            result = db.execute(
                """UPDATE stories SET document=?, revision=revision+1,
                modified=CURRENT_TIMESTAMP WHERE id=? AND revision=?""",
                (json.dumps(story), ident, revision),
            )
            if result.rowcount != 1:
                return conflict()
            if generated:
                db.execute(
                    "INSERT INTO story_art(id,story,png) VALUES(?,?,?)",
                    (generated[0], ident, generated[1]),
                )
            illustrations.prune(db, ident, story)
        return {
            "revision": revision + 1,
            "versions": [p.get("versions", []) for p in chapter["board"]],
        }

    @bp.post("/<ident>")
    def update(ident):
        data = payload()
        story, revision, archived = read(ident)
        if data.get("revision") != revision:
            return conflict()
        action = data.get("action")
        if action == "delete":
            if data.get("confirm") != ident:
                raise ValueError("Confirm permanent deletion.")
        elif action in ("archive", "restore"):
            archived = int(action == "archive")
        else:
            # Do not hold a transaction while waiting for a provider.
            stories.change(story, data)
        with library() as db:
            if action == "delete":
                result = db.execute(
                    "DELETE FROM stories WHERE id=? AND revision=?", (ident, revision)
                )
            else:
                result = db.execute(
                    """UPDATE stories SET document=?, archived=?, modified=CURRENT_TIMESTAMP,
                    revision=revision+1 WHERE id=? AND revision=?""",
                    (json.dumps(story), archived, ident, revision),
                )
            if result.rowcount != 1:
                return conflict()
            if action in ("remove", "merge"):
                illustrations.prune(db, ident, story)
        return {"revision": revision + 1, "story": story} if action != "delete" else {}

    def conflict():
        return {
            "error": "Story changed elsewhere. Copy any unsaved text before reopening."
        }, 409

    return bp
