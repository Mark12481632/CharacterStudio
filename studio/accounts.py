"""Local authentication and account administration for one Waitress process."""

import re
import secrets
from collections import Counter
from contextlib import closing
from datetime import timedelta
from threading import Lock

from flask import Blueprint, abort, g, redirect, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from . import storage

STATUS = """SELECT *, coalesce(last_login,created) <= datetime('now','-90 days') AS stale
            FROM users WHERE deleting=0"""


def verify(user):
    password = request.form.get("password", "")
    if (
        not user
        or user["suspended"]
        or not 1 <= len(password) <= 256
        or not check_password_hash(user["password"], password)
    ):
        raise ValueError("Invalid credentials or unavailable account.")


def sign_in(user):
    session.clear()
    session.update(uid=user["id"], version=user["version"], scope=secrets.token_hex(16))
    session.permanent = True


def install(app, store):
    registry = store / "users.sqlite"
    if not registry.is_file():
        raise RuntimeError("Run python -m studio setup first.")
    with closing(storage.connect(registry)) as db, db:
        for user in db.execute("SELECT id,deleting FROM users").fetchall():
            if user["deleting"]:
                storage.finish_deletion(db, store, user["id"])
            elif not storage.library(store, user["id"]).is_file():
                raise RuntimeError(
                    "Missing account library. Restore the complete backup."
                )

    app.config.update(
        SECRET_KEY=secrets.token_bytes(32),
        SESSION_COOKIE_NAME="studio_session",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Strict",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        SESSION_REFRESH_EACH_REQUEST=False,
    )
    routes = Blueprint("accounts", __name__)
    active = Counter()
    lock = Lock()

    @app.before_request
    def authorize():
        if request.endpoint in (None, "static"):
            return
        db = g.registry = storage.connect(registry)
        account_route = request.blueprint == "accounts"
        # Serialize credential changes with admission, never with rendering or provider calls.
        db.execute("BEGIN IMMEDIATE")
        g.user = db.execute(
            STATUS + " AND id=? AND version=? AND suspended=0",
            (session.get("uid"), session.get("version")),
        ).fetchone()
        if not g.user:
            session.clear()
            if request.endpoint in ("accounts.login", "accounts.register"):
                return
            if request.method == "GET" and request.endpoint in (
                "home",
                "accounts.settings",
                "accounts.manager",
            ):
                return redirect("/login")
            abort(401)
        if request.endpoint in ("accounts.login", "accounts.register"):
            if request.method == "GET":
                return redirect("/account")
            abort(403)
        if g.user["temporary"] and request.endpoint not in (
            "accounts.settings",
            "accounts.change",
            "accounts.logout",
        ):
            if request.endpoint == "home" and request.method == "GET":
                return redirect("/account")
            abort(403)
        if request.method == "POST" and request.headers.get("X-Account") != str(
            g.user["id"]
        ):
            abort(403)
        if not account_route:
            with lock:
                g.admitted = g.user["id"]
                active[g.admitted] += 1
            db.commit()
            db.close()
            g.pop("registry")

    @app.teardown_request
    def release(error):
        if db := g.pop("registry", None):
            db.close()
        if ident := g.pop("admitted", None):
            with lock:
                active[ident] -= 1
                if not active[ident]:
                    del active[ident]

    @routes.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "GET":
            return render_template("account.html", page="login")
        user = g.registry.execute(
            STATUS + " AND name=?", (request.form.get("username", "").strip(),)
        ).fetchone()
        verify(user)
        g.registry.execute(
            "UPDATE users SET last_login=CURRENT_TIMESTAMP WHERE id=?", (user["id"],)
        )
        g.registry.commit()
        sign_in(user)
        return {"url": "/account" if user["temporary"] else "/"}

    def create():
        name = request.form.get("username", "").strip()
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,32}", name):
            raise ValueError("Use 1–32 letters (A–Z), numbers, hyphens or underscores.")
        db = g.registry
        if db.execute("SELECT 1 FROM users WHERE name=?", (name,)).fetchone():
            raise ValueError("Username unavailable.")
        password = secrets.token_urlsafe(18)
        # Skip unpublished directories left by an interrupted registration.
        ident = db.execute(
            "SELECT seq+1 FROM sqlite_sequence WHERE name='users'"
        ).fetchone()[0]
        while storage.library(store, ident).parent.exists():
            ident += 1
        db.execute(
            "INSERT INTO users(id,name,password) VALUES(?,?,?)",
            (ident, name, generate_password_hash(password)),
        )
        path = storage.library(store, ident)
        path.parent.mkdir(mode=0o700)
        try:
            storage.initialise(path)
            db.commit()
        except Exception:
            storage.remove_library(store, ident)
            db.rollback()
            raise
        return {"username": name, "temporary": password}

    @routes.post("/register")
    def register():
        return create()

    @routes.get("/account")
    def settings():
        return render_template("account.html", page="settings")

    @routes.post("/logout")
    def logout():
        db = g.registry
        db.execute("UPDATE users SET version=version+1 WHERE id=?", (g.user["id"],))
        db.commit()
        session.clear()
        return {"url": "/login"}

    @routes.post("/account/password")
    def change():
        verify(g.user)
        password = request.form.get("new", "")
        if (
            not 12 <= len(password) <= 256
            or not password.strip()
            or password == request.form["password"]
        ):
            raise ValueError("Choose a different password of 12–256 characters.")
        if password != request.form.get("repeat"):
            raise ValueError("New passwords do not match.")
        db = g.registry
        db.execute(
            "UPDATE users SET password=?, temporary=0,version=version+1 WHERE id=?",
            (generate_password_hash(password), g.user["id"]),
        )
        user = db.execute(STATUS + " AND id=?", (g.user["id"],)).fetchone()
        db.commit()
        sign_in(user)
        return {"url": "/"}

    def delete(user):
        if user["id"] == 1:
            abort(403)
        verify(g.user)
        if request.form.get("confirm") != "DELETE " + user["name"]:
            raise ValueError("Type DELETE followed by a space and the exact username.")
        ident = user["id"]
        with lock:
            if active[ident]:
                raise ValueError(
                    "Account in use. Wait for requests to finish and retry."
                )
        db = g.registry
        # Commit revocation first so interrupted file removal can resume at startup.
        db.execute("UPDATE users SET deleting=1 WHERE id=?", (ident,))
        db.commit()
        storage.finish_deletion(db, store, ident)
        db.commit()

    @routes.post("/account/delete")
    def delete_self():
        delete(g.user)
        session.clear()
        return {"url": "/login"}

    @routes.route("/accounts", methods=["GET", "POST"])
    def manager():
        if g.user["id"] != 1:
            abort(403)
        db = g.registry
        if request.method == "GET":
            users = db.execute(STATUS + " ORDER BY name").fetchall()
            sizes = {
                u["id"]: storage.library(store, u["id"]).stat().st_size for u in users
            }
            return render_template(
                "account.html", page="manager", users=users, sizes=sizes
            )
        action = request.form.get("action")
        if action == "create":
            return create()
        ident = request.form.get("id", type=int)
        if ident == 1:
            abort(403)
        user = db.execute(STATUS + " AND id=?", (ident,)).fetchone()
        if not user:
            abort(404)
        if action == "delete":
            if not user["stale"]:
                abort(403)
            delete(user)
        elif action == "reset":
            password = secrets.token_urlsafe(18)
            db.execute(
                "UPDATE users SET password=?,temporary=1,version=version+1 WHERE id=?",
                (generate_password_hash(password), ident),
            )
            db.commit()
            return {"username": user["name"], "temporary": password}
        elif action in ("suspend", "reactivate"):
            db.execute(
                "UPDATE users SET suspended=?,version=version+1 WHERE id=?",
                (action == "suspend", ident),
            )
            db.commit()
        else:
            abort(400)
        return {"url": "/accounts"}

    app.register_blueprint(routes)
