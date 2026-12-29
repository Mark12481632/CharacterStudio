from contextlib import closing
from io import BytesIO

from flask import Blueprint, abort, render_template, request, send_file
from werkzeug.utils import secure_filename

from . import pdfs


def routes(connect):
    bp = Blueprint("pdfs", __name__, url_prefix="/pdfs")

    @bp.get("")
    def library():
        with closing(connect()) as db:
            return render_template("pdfs.html", documents=pdfs.library(db))

    @bp.get("/new", defaults={"ident": None})
    @bp.get("/<int:ident>/edit")
    def editor(ident):
        with closing(connect()) as db:
            try:
                model = pdfs.plan(db, ident, request.args.get("album", type=int))
            except ValueError as error:
                return render_template(
                    "pdfs.html", documents=pdfs.library(db), warning=str(error)
                ), 409
        if not ident:
            selected = request.args.getlist("image", type=int)
            model["order"] = list(
                dict.fromkeys(i for i in selected if i in model["available"])
            )
        return render_template("pdf_editor.html", **model)

    @bp.post("/generate", defaults={"ident": None})
    @bp.post("/<int:ident>/generate")
    def generate(ident):
        form = request.form
        with closing(connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            return {
                "id": pdfs.generate(
                    db,
                    ident,
                    form.get("album", type=int),
                    form.get("title", ""),
                    [int(i) for i in form.getlist("image")],
                )
            }

    @bp.get("/<int:ident>")
    def view(ident):
        with closing(connect()) as db:
            row = db.execute(
                "SELECT title,content FROM documents WHERE id=?", (ident,)
            ).fetchone()
        if row is None:
            abort(404)
        return send_file(
            BytesIO(row["content"]),
            mimetype="application/pdf",
            as_attachment=request.args.get("download") == "1",
            download_name=(secure_filename(row["title"]) or f"gallery-{ident}")
            + ".pdf",
        )

    @bp.post("/<int:ident>/delete")
    def delete(ident):
        with closing(connect()) as db, db:
            db.execute("DELETE FROM documents WHERE id=?", (ident,))
        return {}

    return bp
