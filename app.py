"""
Surf Window -- a Flask web app (GIN446 team project).

Surf forecasts for Lebanese coastal spots. Content comes from the Open-Meteo
API (see api_client.py). The only data stored is user accounts and their
favorite spots (see models.py). Authentication is email + password with
Flask sessions.

Run locally:   flask run --debug    ->   http://127.0.0.1:5000
"""
import os
from functools import wraps

from flask import (Flask, render_template, request, redirect, url_for,
                   session, flash, abort)
from werkzeug.security import generate_password_hash, check_password_hash

from models import db, User, Favorite
import api_client
from validators import validate_signup, validate_login, validate_spot

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me")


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
    user = None
    favorite_ids = set()
    if "user_id" in session:
        user = User.query.get(session["user_id"])
        if user:
            favorite_ids = {f.spot_key for f in user.favorites}
    return {"current_user": user, "favorite_ids": favorite_ids}


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in first.")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


# ---------- content (from Open-Meteo) ------------------------------
@app.route("/")
def home():
    """Home page: pick a spot."""
    return render_template("home.html", spots=api_client.SPOTS)


@app.route("/forecast/<spot_key>")
def forecast(spot_key):
    """Surf forecast page for one spot."""
    errors, spot_key = validate_spot(spot_key)
    if errors:
        abort(404)
    result = api_client.get_spot_forecast(spot_key)
    return render_template("forecast.html", result=result, spot_key=spot_key)


# ===================================================================
# AUTHENTICATION  --  YOU BUILD THIS (sign-up, log-in, log-out, sessions)
# ===================================================================
# This is YOUR work. The routes below are stubs. Implement them using what
# you learned in the "Sessions & Login" slides. Tools already imported for
# you at the top: generate_password_hash, check_password_hash, session,
# and the validators validate_signup / validate_login.
#
# What each route should do:
#   signup (POST): validate the form; reject an email that already exists;
#                  hash the password; create the User; store session["user_id"];
#                  redirect home.
#   login  (POST): validate; find the user by email; check_password_hash;
#                  on success store session["user_id"]; else show an error.
#   logout        : session.clear(); redirect home.
# A worked version of favorites below shows how session["user_id"] is used.


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        errors, email = validate_signup(request.form)
        data = {"email": email}

        # Check whether the email is already registered.
        if not errors and User.query.filter_by(email=email).first():
            errors["email"] = "An account with this email already exists."

        if errors:
            return render_template(
                "signup.html", errors=errors, data=data
            )

        # Hash the password before storing it.
        password_hash = generate_password_hash(
            request.form.get("password")
        )

        # Create and save the new user.
        user = User(email=email, password_hash=password_hash)
        db.session.add(user)
        db.session.commit()

        # Log in the newly registered user.
        session.clear()
        session["user_id"] = user.id

        flash("Your account was created successfully!")
        return redirect(url_for("home"))

    return render_template("signup.html", errors={}, data={})


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        errors, email = validate_login(request.form)
        data = {"email": email}

        if errors:
            return render_template(
                "login.html", errors=errors, data=data
            )

        # Find the user using their email.
        user = User.query.filter_by(email=email).first()

        # Verify the submitted password.
        if user is None or not check_password_hash(
            user.password_hash, request.form.get("password")
        ):
            errors["password"] = "Invalid email or password."
            return render_template(
                "login.html", errors=errors, data=data
            )

        # Start a new authenticated session.
        session.clear()
        session["user_id"] = user.id

        flash("You are now logged in!")
        return redirect(url_for("home"))

    return render_template("login.html", errors={}, data={})


@app.route("/logout")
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
    spot_key = request.form.get("spot_key", "").strip()
    if spot_key:
        exists = Favorite.query.filter_by(
            user_id=session["user_id"], spot_key=spot_key).first()
        if exists:
            flash("Already in your favorites.")
        else:
            db.session.add(Favorite(
                user_id=session["user_id"], spot_key=spot_key,
                spot_name=request.form.get("spot_name", "")))
            db.session.commit()
            flash("Saved to favorites.")
    return redirect(request.form.get("next") or url_for("favorites"))


@app.route("/favorites/remove", methods=["POST"])
@login_required
def favorites_remove():
    spot_key = request.form.get("spot_key", "").strip()
    fav = Favorite.query.filter_by(
        user_id=session["user_id"], spot_key=spot_key).first()
    if fav:
        db.session.delete(fav)
        db.session.commit()
        flash("Removed from favorites.")
    return redirect(request.form.get("next") or url_for("favorites"))


if __name__ == "__main__":
    app.run(debug=True)
