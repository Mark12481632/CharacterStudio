"""Offline setup and private SQLite libraries. Run setup and rollback while stopped."""

import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from werkzeug.security import generate_password_hash

from . import galleries, pdfs

ROOT = Path(__file__).resolve().parent.parent / "instance"


def connect(path):
    db = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)
    db.execute("PRAGMA foreign_keys=ON")
    db.row_factory = sqlite3.Row
    return db


def library(store, ident):
    return store / str(ident) / "studio.sqlite"


def initialise(path):
    path.parent.mkdir(mode=0o700, exist_ok=True)
    path.touch(mode=0o600, exist_ok=True)
    with closing(connect(path)) as db:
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

        if "positions" not in {
            r["name"] for r in db.execute("PRAGMA table_info(originals)")
        }:
            db.execute("ALTER TABLE originals ADD COLUMN positions TEXT")
            db.commit()

        galleries.initialise(db)
        pdfs.initialise(db)
        if (
            db.execute("PRAGMA quick_check").fetchone()[0] != "ok"
            or db.execute("PRAGMA foreign_key_check").fetchone()
        ):
            raise ValueError("Library integrity check failed.")


def setup(root, password):
    root = root.resolve()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    store = root / "accounts"
    if store.exists() or (root / "rolled-back").exists():
        raise ValueError("Account data already exists. Setup refused.")
    if not password.strip() or len(password) > 256:
        raise ValueError("Enter a temporary password of 1–256 characters.")
    with TemporaryDirectory(dir=root) as staging:
        stage = Path(staging)
        legacy = root / "studio.sqlite"
        target = library(stage, 1)
        if legacy.exists():
            # The stopped original remains the pre-upgrade backup. Upgrade only a copy.
            target.parent.mkdir(mode=0o700)
            with (
                closing(sqlite3.connect(legacy.as_uri() + "?mode=ro", uri=True)) as src,
                closing(sqlite3.connect(target)) as dest,
            ):
                src.backup(dest)
        initialise(target)
        with closing(sqlite3.connect(stage / "users.sqlite")) as db, db:
            db.execute("""CREATE TABLE users(
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              name TEXT NOT NULL UNIQUE COLLATE NOCASE,
              password TEXT NOT NULL,
              temporary INTEGER NOT NULL DEFAULT 1,
              suspended INTEGER NOT NULL DEFAULT 0,
              version INTEGER NOT NULL DEFAULT 1,
              created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
              last_login TEXT,
              deleting INTEGER NOT NULL DEFAULT 0,
              CHECK((id=1)=(name='mdr')),
              CHECK(id!=1 OR (suspended=0 AND deleting=0))
            )""")
            db.execute(
                "INSERT INTO users(name,password) VALUES('mdr',?)",
                (generate_password_hash(password),),
            )
        stage.rename(store)


def rollback(root):
    store = root / "accounts"
    archive = root / "rolled-back"
    if (
        archive.exists()
        or not (store / "users.sqlite").is_file()
        or not (root / "studio.sqlite").is_file()
    ):
        raise ValueError(
            "Rollback requires a legacy backup, active accounts and no previous archive."
        )
    with closing(
        sqlite3.connect(
            (root / "studio.sqlite").resolve().as_uri() + "?mode=ro", uri=True
        )
    ) as db:
        if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("Legacy backup failed integrity check.")
    store.rename(archive)


def remove_library(store, ident):
    if ident == 1:
        raise ValueError("Protected account.")
    folder = library(store, ident).parent
    if folder.exists():
        shutil.rmtree(folder)


def finish_deletion(db, store, ident):
    remove_library(store, ident)
    db.execute("DELETE FROM users WHERE id=? AND deleting=1", (ident,))
