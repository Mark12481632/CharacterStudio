"""SQLite gallery memberships. Call mutations inside one immediate transaction."""

import unicodedata

MAIN = 1


def initialise(db):
    db.executescript("""
    BEGIN IMMEDIATE;
    CREATE TABLE IF NOT EXISTS albums(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        name_key TEXT NOT NULL UNIQUE
    );
    INSERT OR IGNORE INTO albums VALUES(1,'Gallery','gallery');
    CREATE TABLE IF NOT EXISTS memberships(
        album INTEGER NOT NULL REFERENCES albums(id) ON DELETE CASCADE,
        image INTEGER NOT NULL REFERENCES gallery(id) ON DELETE CASCADE,
        PRIMARY KEY(album,image)
    );
    CREATE INDEX IF NOT EXISTS image_albums ON memberships(image,album);
    CREATE TRIGGER IF NOT EXISTS new_image AFTER INSERT ON gallery BEGIN
        INSERT INTO memberships VALUES(1,NEW.id);
    END;
    INSERT INTO memberships
        SELECT 1,id FROM gallery WHERE NOT EXISTS
        (SELECT 1 FROM memberships WHERE image=gallery.id);
    COMMIT;
    """)


def listing(db):
    return db.execute("""
        SELECT a.id,a.name,count(m.image) AS total
        FROM albums a LEFT JOIN memberships m ON a.id=m.album
        GROUP BY a.id ORDER BY a.id!=1,a.name_key
    """).fetchall()


def page_of(db, album, page):
    albums = listing(db)
    current = next((a for a in albums if a["id"] == album), None)
    if current is None:
        return None
    page = max(1, min(page, (current["total"] + 11) // 12))
    shots = db.execute(
        """
        SELECT g.id,prompt,mode,quality,names,created,directions,
            (SELECT count(*) FROM memberships WHERE image=g.id) AS refs
        FROM memberships m JOIN gallery g ON g.id=m.image
        LEFT JOIN originals o ON o.id=g.id
        WHERE m.album=? ORDER BY g.id DESC LIMIT 13 OFFSET ?
    """,
        (album, (page - 1) * 12),
    ).fetchall()
    return dict(albums=albums, current=current, page=page, shots=shots)


def require_album(db, ident):
    if not db.execute("SELECT 1 FROM albums WHERE id=?", (ident,)).fetchone():
        raise ValueError("Gallery unavailable. Refresh and try again.")


def manage(db, action, ident, name):
    if action not in ("create", "rename", "delete"):
        raise ValueError("Unknown gallery operation.")
    if action != "create":
        require_album(db, ident)
        if ident == MAIN:
            raise ValueError("Gallery cannot be renamed or deleted.")
    if action == "delete":
        # Rescue only images whose last membership would disappear.
        added = db.execute(
            """
            INSERT INTO memberships
            SELECT 1,m.image FROM memberships m WHERE m.album=?
            AND NOT EXISTS (SELECT 1 FROM memberships other
                            WHERE other.image=m.image AND other.album!=m.album)
        """,
            (ident,),
        ).rowcount
        db.execute("DELETE FROM albums WHERE id=?", (ident,))
        return {"returned": added}
    name = unicodedata.normalize("NFC", " ".join(name.split()))
    if not 1 <= len(name) <= 60:
        raise ValueError("Enter a gallery name of 1–60 characters.")
    key = name.casefold()
    if db.execute(
        "SELECT 1 FROM albums WHERE name_key=? AND id!=?",
        (key, ident if action == "rename" else 0),
    ).fetchone():
        raise ValueError("That gallery name is already in use.")
    if action == "create":
        ident = db.execute(
            "INSERT INTO albums(name,name_key) VALUES(?,?)", (name, key)
        ).lastrowid
    else:
        db.execute("UPDATE albums SET name=?,name_key=? WHERE id=?", (name, key, ident))
    return {"id": ident}


def change(db, action, source, destination, ids, confirmed):
    if action not in ("move", "copy", "delete") or not ids or len(ids) > 12:
        raise ValueError("Select images on this page and choose an action.")
    require_album(db, source)
    if action != "delete":
        require_album(db, destination)
        if source == destination:
            raise ValueError("Choose a different destination.")
    added = removed = deleted = 0
    for ident in sorted(ids):
        if not db.execute(
            "SELECT 1 FROM memberships WHERE album=? AND image=?", (source, ident)
        ).fetchone():
            if action == "delete":
                continue
            raise ValueError("The selection has changed. Refresh and try again.")
        if action != "delete":
            added += db.execute(
                "INSERT OR IGNORE INTO memberships VALUES(?,?)", (destination, ident)
            ).rowcount
        if action != "copy":
            removed += db.execute(
                "DELETE FROM memberships WHERE album=? AND image=?", (source, ident)
            ).rowcount
        if (
            action == "delete"
            and not db.execute(
                "SELECT 1 FROM memberships WHERE image=?", (ident,)
            ).fetchone()
        ):
            if ident not in confirmed:
                raise ValueError(
                    "This is now the last copy. Refresh and confirm permanent deletion."
                )
            deleted += db.execute("DELETE FROM gallery WHERE id=?", (ident,)).rowcount
    return {"added": added, "removed": removed, "deleted": deleted}
