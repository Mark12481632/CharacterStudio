"""Persistent PDF snapshots and their ordered, nullable source references."""

from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

LOCKED = "Read-only. A source image was permanently deleted. This PDF cannot be edited or regenerated."


def initialise(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS documents(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        album INTEGER REFERENCES albums(id) ON DELETE SET NULL,
        generated TEXT DEFAULT CURRENT_TIMESTAMP,
        content BLOB NOT NULL
    );
    CREATE TABLE IF NOT EXISTS document_pages(
        document INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
        position INTEGER NOT NULL,
        image INTEGER REFERENCES gallery(id) ON DELETE SET NULL,
        PRIMARY KEY(document,position)
    );
    CREATE INDEX IF NOT EXISTS page_sources ON document_pages(image);
    """)


def library(db):
    return db.execute("""
      SELECT d.id,d.title,d.generated,a.name,count(*) AS total,
             count(*)-count(p.image) AS missing
      FROM documents d JOIN document_pages p ON d.id=p.document
      LEFT JOIN albums a ON a.id=d.album
      GROUP BY d.id ORDER BY d.generated DESC,d.id DESC
    """).fetchall()


def plan(db, ident, album=None):
    title = ""
    order = []
    if ident is not None:
        row = db.execute(
            "SELECT title,album FROM documents WHERE id=?", (ident,)
        ).fetchone()
        if not row:
            raise ValueError("PDF no longer exists.")
        title, album = row
        order = [
            p[0]
            for p in db.execute(
                "SELECT image FROM document_pages WHERE document=? ORDER BY position",
                (ident,),
            )
        ]
        if None in order:
            raise ValueError(LOCKED)
    if album is None:
        if ident is None:
            raise ValueError("Select a gallery.")
        name = "All galleries"
        available = [
            r[0] for r in db.execute("SELECT id FROM gallery ORDER BY id DESC")
        ]
    else:
        row = db.execute("SELECT name FROM albums WHERE id=?", (album,)).fetchone()
        if not row:
            raise ValueError("Gallery no longer exists.")
        name = row[0]
        available = [
            r[0]
            for r in db.execute(
                "SELECT image FROM memberships WHERE album=? ORDER BY image DESC",
                (album,),
            )
        ]
    return dict(
        ident=ident,
        album=album,
        name=name,
        title=title,
        order=order,
        available=list(dict.fromkeys(available + order)),
    )


def render(title, photos):
    buffer = BytesIO()
    pdf = Canvas(buffer, pagesize=A4, pageCompression=1)
    pdf.setTitle(title)
    margin = 15 * mm
    for photo in photos:
        picture = ImageReader(BytesIO(photo))
        pdf.drawImage(
            picture,
            margin,
            margin,
            A4[0] - 2 * margin,
            A4[1] - 2 * margin,
            preserveAspectRatio=True,
            anchor="c",
            mask="auto",
        )
        pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def generate(db, ident, album, title, order):
    # Check the original saved sequence before accepting any replacement.
    current = plan(db, ident, album)
    title = " ".join(title.split())
    if not 1 <= len(title) <= 100:
        raise ValueError("Enter a PDF name of 1–100 characters.")
    if (
        not order
        or len(set(order)) != len(order)
        or not set(order) <= set(current["available"])
    ):
        raise ValueError(
            "Choose one or more distinct, available images. Refresh if the gallery changed."
        )
    photos = (
        db.execute("SELECT photo FROM gallery WHERE id=?", (i,)).fetchone()[0]
        for i in order
    )
    content = render(title, photos)
    if ident is not None:
        db.execute(
            "UPDATE documents SET title=?,content=?,generated=CURRENT_TIMESTAMP WHERE id=?",
            (title, content, ident),
        )
        db.execute("DELETE FROM document_pages WHERE document=?", (ident,))
    else:
        ident = db.execute(
            "INSERT INTO documents(title,album,content) VALUES(?,?,?)",
            (title, album, content),
        ).lastrowid
    db.executemany(
        "INSERT INTO document_pages VALUES(?,?,?)",
        ((ident, n, i) for n, i in enumerate(order, 1)),
    )
    return ident
