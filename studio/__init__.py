import json
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from threading import Lock

from flask import Flask, Response, abort, render_template, request

from . import images, lettering


def create_app(directory=None):
    app = Flask(__name__)
    app.config.update(
        TEMPLATES_AUTO_RELOAD=True,
        MAX_CONTENT_LENGTH=12 * 1024**2,
        TRUSTED_HOSTS=["localhost", "127.0.0.1"],
    )
    root = Path(directory or app.instance_path)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    busy = Lock()

    def connect():
        db = sqlite3.connect(root / "studio.sqlite")
        db.execute("PRAGMA foreign_keys=ON")
        db.row_factory = sqlite3.Row
        return db

    with closing(connect()) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS characters(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT UNIQUE,photo BLOB);
        CREATE TABLE IF NOT EXISTS gallery(id INTEGER PRIMARY KEY AUTOINCREMENT,prompt TEXT,mode TEXT,names TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP,photo BLOB);
        CREATE TABLE IF NOT EXISTS originals(id INTEGER PRIMARY KEY REFERENCES gallery(id) ON DELETE CASCADE, photo BLOB, directions TEXT, targets TEXT);
        """)

        if "quality" not in {
            row["name"] for row in db.execute("PRAGMA table_info(gallery)")
        }:
            db.execute(
                "ALTER TABLE gallery ADD COLUMN quality TEXT NOT NULL DEFAULT 'high'"
            )
            db.commit()

    @app.before_request
    def guard():
        if request.method == "POST" and request.headers.get("X-Studio") != "1":
            abort(403)

    @app.after_request
    def protect(response):
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
            }
        )
        return response

    @app.errorhandler(413)
    def too_large(error):
        return {"error": "Upload must be below 12 MiB including form data."}, 413

    @app.errorhandler(ValueError)
    def invalid(error):
        return {"error": str(error)}, 400

    @app.get("/")
    def home():
        page = max(1, request.args.get("page", 1, type=int))
        with closing(connect()) as db:
            cast = db.execute("SELECT id,name FROM characters ORDER BY id").fetchall()
            shots = db.execute(
                "SELECT gallery.id,prompt,mode,quality,names,created,directions FROM gallery LEFT JOIN originals USING(id) ORDER BY id DESC LIMIT 13 OFFSET ?",
                ((page - 1) * 12,),
            ).fetchall()
        return render_template(
            "index.html",
            cast=cast,
            presets=images.PRESETS,
            shots=shots,
            labels={
                row["id"]: [
                    lettering.Line(*line).label
                    for line in json.loads(row["directions"])
                    if line[0]
                ]
                for row in shots
                if row["directions"]
            },
            page=page,
            ready=bool(os.getenv("OPENAI_API_KEY")),
        )

    @app.get("/<kind>/<int:ident>")
    def photo(kind, ident):
        if kind not in ("characters", "gallery"):
            abort(404)
        with closing(connect()) as db:
            row = db.execute(
                f"SELECT photo FROM {kind} WHERE id=?", (ident,)
            ).fetchone()
        if row is None:
            abort(404)
        return Response(
            row[0], mimetype="image/png" if kind == "gallery" else "image/jpeg"
        )

    @app.post("/characters")
    def add():
        name = request.form.get("name", "").strip()
        if not re.fullmatch(r"[\w][\w '-]{0,39}", name) or "photo" not in request.files:
            raise ValueError(
                "Choose a photo and a name of 1–40 letters, numbers, spaces, apostrophes, underscores or hyphens."
            )
        data = images.normalize(request.files["photo"])
        with closing(connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            names = [r[0].casefold() for r in db.execute("SELECT name FROM characters")]
            if len(names) >= 10 or name.casefold() in names:
                raise ValueError("Use a unique name. The library holds ten characters.")
            db.execute("INSERT INTO characters(name,photo) VALUES(?,?)", (name, data))
        return {}

    @app.post("/remove/<int:ident>")
    def remove(ident):
        with closing(connect()) as db, db:
            db.execute("DELETE FROM characters WHERE id=?", (ident,))
        return {}

    @app.post("/gallery/<int:ident>/delete")
    def delete_image(ident):
        with closing(connect()) as db, db:
            db.execute("DELETE FROM gallery WHERE id=?", (ident,))
        return {}

    @app.post("/matches")
    def matches():
        with closing(connect()) as db:
            names = [r[0] for r in db.execute("SELECT name FROM characters")]
        scene, lines = lettering.parse(request.form.get("prompt", "")[:8000], names)
        return {
            "localLettering": True,
            "names": images.match(
                scene + "\n" + "\n".join(line.who for line in lines), names
            ),
        }

    @app.post("/gallery/<int:ident>/aim")
    def aim(ident):
        with closing(connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM originals WHERE id=?", (ident,)).fetchone()
            if row is None:
                abort(404)
            boxes = lettering.layout(
                [lettering.Line(*line) for line in json.loads(row["directions"])]
            )
            bubbles = [b for b in boxes if b.target]
            targets = json.loads(row["targets"])
            index = request.form.get("index", type=int)
            x = request.form.get("x", type=int)
            y = request.form.get("y", type=int)
            if (
                index is None
                or not 0 <= index < len(bubbles)
                or x is None
                or not 0 <= x < 1024
                or y is None
                or not bubbles[index].rect[3] < y < 1024
            ):
                raise ValueError("Choose a point below the bubble inside the image.")
            targets[index] = (x, y)
            for box, target in zip(bubbles, targets, strict=True):
                box.target = target
            data = lettering.compose(row["photo"], boxes)
            db.execute("UPDATE gallery SET photo=? WHERE id=?", (data, ident))
            db.execute(
                "UPDATE originals SET targets=? WHERE id=?",
                (json.dumps(targets), ident),
            )
        return {}

    @app.post("/generate")
    def generate():
        prompt = request.form.get("prompt", "").strip()
        mode = request.form.get("mode", "auto")
        quality = request.form.get("quality", "high")
        if quality not in images.PRESETS:
            raise ValueError("Choose High or Low image quality.")
        if not 1 <= len(prompt) <= 8000 or mode not in ("auto", "low"):
            raise ValueError("Enter 1–8,000 characters and select a moderation level.")
        if not busy.acquire(blocking=False):
            return {"error": "Another generation is running."}, 409
        try:
            with closing(connect()) as db, db:
                cast = dict(db.execute("SELECT name,photo FROM characters"))
                scene, lines = lettering.parse(prompt, list(cast))
                boxes = lettering.layout(lines)
                names = images.match(
                    scene + "\n" + "\n".join(line.who for line in lines), list(cast)
                )
                data = images.render(
                    os.getenv("OPENAI_API_KEY"),
                    lettering.instruction(scene, boxes),
                    mode,
                    {n: cast[n] for n in names},
                    quality=quality,
                )
                saved = db.execute(
                    "INSERT INTO gallery(prompt,mode,quality,names,photo) VALUES(?,?,?,?,?)",
                    (
                        prompt,
                        mode,
                        quality,
                        ", ".join(names),
                        lettering.compose(data, boxes),
                    ),
                )
                targets = [box.target for box in boxes if box.target]
                if targets:
                    db.execute(
                        "INSERT INTO originals VALUES (?,?,?,?)",
                        (
                            saved.lastrowid,
                            data,
                            json.dumps(
                                [(line.who, line.kind, line.text) for line in lines]
                            ),
                            json.dumps(targets),
                        ),
                    )
            return {}
        finally:
            busy.release()

    return app
