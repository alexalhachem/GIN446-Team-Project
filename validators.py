
"""Server-side validation for sign-up and log-in."""

import re
from api_client import SPOTS

EMAIL = re.compile(r"^[\w.+-]+@[\w-]+\.[\w.-]+$")


def validate_signup(form):
    errors = {}

    email = form.get("email", "").strip().lower()
    password = form.get("password", "")
    confirm = form.get("confirm", "")

    if email == "":
        errors["email"] = "Email is required."
    elif not EMAIL.match(email):
        errors["email"] = "Enter a valid email address."

    if password == "":
        errors["password"] = "Password is required."
    elif len(password) < 6:
        errors["password"] = "Password must be at least 6 characters."

    if confirm == "":
        errors["confirm"] = "Please confirm your password."
    elif confirm != password:
        errors["confirm"] = "Passwords do not match."

    return errors, email


def validate_login(form):
    errors = {}

    email = form.get("email", "").strip().lower()
    password = form.get("password", "")

    if email == "":
        errors["email"] = "Email is required."

    if password == "":
        errors["password"] = "Password is required."

    return errors, email


def validate_spot(spot_key):
    """Check that the spot key from the URL is one of our spots."""

    errors = {}
    spot_key = spot_key.strip().lower()

    if spot_key not in SPOTS:
        errors["spot"] = "Unknown spot."

    return errors, spot_key
