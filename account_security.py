"""Session, CSRF and redirect helpers for accounts and favorites."""
import hmac
import secrets
import sqlite3
from functools import wraps

from flask import abort, flash, redirect, request, session, url_for
from sqlalchemy import event
from sqlalchemy.engine import Engine

from models import db, User


@event.listens_for(Engine, "connect")
def enable_sqlite_foreign_keys(connection, record):
    if isinstance(connection, sqlite3.Connection):
        connection.execute("PRAGMA foreign_keys=ON")


def current_user():
    user_id = session.get("user_id")
    if type(user_id) is not int or not 0 < user_id <= 9223372036854775807:
        session.pop("user_id", None)
        return None
    user = db.session.get(User, user_id)
    if user is None:
        session.clear()
    return user


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            flash("Please log in first.")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    return session["csrf_token"]


def init_security(app):
    app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.before_request
    def protect_account_forms():
        if request.method == "POST" and request.endpoint in {
                "signup", "login", "logout", "favorites_add", "favorites_remove"}:
            expected = session.get("csrf_token")
            submitted = request.form.get("csrf_token", "")
            if (not isinstance(expected, str) or not submitted
                    or not hmac.compare_digest(expected.encode(), submitted.encode())):
                abort(400, description="Invalid or missing CSRF token. Reload the page and try again.")


def favorite_redirect():
    """Only allow the existing favorites page or a known forecast page."""
    from api_client import SPOTS

    target = request.form.get("next", "")
    allowed = {url_for("favorites")}
    allowed.update(url_for("forecast", spot_key=key) for key in SPOTS)
    return redirect(target if target in allowed else url_for("favorites"))
