"""
Surf Window -- a Flask web app (GIN446 team project).

Surf forecasts for Lebanese coastal spots. Content comes from the Open-Meteo
API (see api_client.py). The only data stored is user accounts and their
favorite spots (see models.py). Authentication is email + password with
Flask sessions.

Run locally:   flask run --debug    ->   http://127.0.0.1:5000
"""
import os
import secrets

from flask import (Flask, render_template, request, redirect, url_for,
                   session, flash, abort, jsonify)
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from account_security import current_user, favorite_redirect, init_security, login_required

from models import db, User, Favorite
import api_client
from validators import validate_signup, validate_login, validate_spot

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
init_security(app)


def database_uri():
    """PostgreSQL on Render (DATABASE_URL), else a local SQLite file."""
    url = os.environ.get("DATABASE_URL")
    if url:
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql://", 1)
        if url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
        return url
    return "sqlite:///" + os.path.abspath("app.db")


app.config["SQLALCHEMY_DATABASE_URI"] = database_uri()
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db.init_app(app)
with app.app_context():
    db.create_all()


@app.context_processor
def inject_globals():
    """Make the logged-in user (and their favorite spot keys) available in templates."""
    user = current_user()
    favorite_ids = {f.spot_key for f in user.favorites} if user else set()
    return {"current_user": user, "favorite_ids": favorite_ids}


# ---------- content (from Open-Meteo) ------------------------------
@app.route("/")
def home():
    """Home page: pick a spot."""
    return render_template("home.html", spots=api_client.SPOTS)


@app.route("/forecast/<spot_key>")
def forecast(spot_key):
    """Surf forecast page for one spot. The browser fetches Open-Meteo itself."""
    errors, spot_key = validate_spot(spot_key)
    if errors:
        abort(404)
    spot = api_client.SPOTS[spot_key]
    return render_template("forecast.html", spot=spot, spot_key=spot_key)


@app.route("/api/forecast/<spot_key>", methods=["POST"])
def api_forecast(spot_key):
    """Receive raw Open-Meteo data fetched by the browser, rate it, send it back."""
    errors, spot_key = validate_spot(spot_key)
    if errors:
        abort(404)
    data = request.get_json(silent=True) or {}
    try:
        days = api_client.build_forecast(data["marine"], data["wind"])
    except (KeyError, TypeError, ValueError, IndexError):
        return jsonify({"ok": False, "error": "Bad forecast data."}), 400
    html = render_template("forecast_days.html", days=days)
    return jsonify({"ok": True, "days": days, "html": html})


# ---------- authentication -----------------------------------------
@app.route("/signup", methods=["GET", "POST"])
def signup():
    errors, data = {}, {}
    if request.method == "POST":
        errors, email = validate_signup(request.form)
        data = {"email": email}
        if not errors:
            if User.query.filter(func.lower(User.email) == email).first():
                errors["email"] = "An account with this email already exists."
            else:
                user = User(email=email, password_hash=generate_password_hash(
                    request.form["password"], method="scrypt"))
                db.session.add(user)
                try:
                    db.session.commit()
                except IntegrityError:
                    db.session.rollback()
                    errors["email"] = "An account with this email already exists."
                else:
                    session.clear()
                    session["user_id"] = user.id
                    flash("Your account was created successfully!")
                    return redirect(url_for("home"))
    return render_template("signup.html", errors=errors, data=data)


@app.route("/login", methods=["GET", "POST"])
def login():
    errors, data = {}, {}
    if request.method == "POST":
        errors, email = validate_login(request.form)
        data = {"email": email}
        if not errors:
            user = User.query.filter(func.lower(User.email) == email).first()
            if user and check_password_hash(user.password_hash, request.form["password"]):
                session.clear()
                session["user_id"] = user.id
                flash("You are now logged in!")
                return redirect(url_for("home"))
            errors["password"] = "Invalid email or password."
    return render_template("login.html", errors=errors, data=data)


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    # Remove all information stored in the current session.
    session.clear()

    flash("You have been logged out.")
    return redirect(url_for("home"))

# ---------- favorites (login required) -----------------------------
@app.route("/favorites")
@login_required
def favorites():
    items = Favorite.query.filter_by(user_id=session["user_id"]).all()
    return render_template("favorites.html", favorites=items)


@app.route("/favorites/add", methods=["POST"])
@login_required
def favorites_add():
    errors, spot_key = validate_spot(request.form.get("spot_key", ""))
    if errors:
        abort(400, description="Unknown spot.")
    exists = Favorite.query.filter_by(
        user_id=session["user_id"], spot_key=spot_key).first()
    if exists:
        flash("Already in your favorites.")
    else:
        db.session.add(Favorite(
            user_id=session["user_id"], spot_key=spot_key,
            spot_name=api_client.SPOTS[spot_key]["name"]))
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("Already in your favorites.")
        else:
            flash("Saved to favorites.")
    return favorite_redirect()


@app.route("/favorites/remove", methods=["POST"])
@login_required
def favorites_remove():
    errors, spot_key = validate_spot(request.form.get("spot_key", ""))
    if errors:
        abort(400, description="Unknown spot.")
    fav = Favorite.query.filter_by(
        user_id=session["user_id"], spot_key=spot_key).first()
    if fav:
        db.session.delete(fav)
        db.session.commit()
        flash("Removed from favorites.")
    return favorite_redirect()


if __name__ == "__main__":
    app.run(debug=True)
