
"""Server-side validation for sign-up and log-in."""

import re
from api_client import SPOTS

EMAIL = re.compile(
    r"[a-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[a-z0-9!#$%&'*+/=?^_`{|}~-]+)*@"
    r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
    r"[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?"
)


def valid_email(email):
    return (len(email) <= 254 and len(email.split("@", 1)[0]) <= 64
            and EMAIL.fullmatch(email) is not None)


def validate_signup(form):
    errors = {}

    email = form.get("email", "").strip().lower()
    password = form.get("password", "")
    confirm = form.get("confirm", "")

    if email == "":
        errors["email"] = "Email is required."
    elif not valid_email(email):
        errors["email"] = "Enter a valid email address."

    if password == "":
        errors["password"] = "Password is required."
    elif len(password) < 6:
        errors["password"] = "Password must be at least 6 characters."
    if not confirm:
        errors["confirm"] = "Password confirmation is required."
    elif confirm != password:
        errors["confirm"] = "Passwords do not match."

    return errors, email


def validate_login(form):
    errors = {}

    email = form.get("email", "").strip().lower()
    password = form.get("password", "")

    if email == "":
        errors["email"] = "Email is required."
    elif not valid_email(email):
        errors["email"] = "Enter a valid email address."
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
