"""Local account/favorites tests; never connect to the project's app.db."""
import importlib
from contextlib import closing
import os
from pathlib import Path
import re
import sqlite3
import unittest
import uuid
from unittest.mock import patch

from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash


class AccountsFavoritesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.database = Path(__file__).resolve().parent / (".tmp-accounts-" + uuid.uuid4().hex + ".db")
        with patch.dict(os.environ, {
                "DATABASE_URL": "sqlite:///" + cls.database.as_posix(),
                "SECRET_KEY": "test-only-session-key"}):
            cls.module = importlib.import_module("app")
        cls.app = cls.module.app
        cls.app.config.update(TESTING=True)
        cls.db = cls.module.db
        cls.User = cls.module.User
        cls.Favorite = cls.module.Favorite
        with cls.app.app_context():
            assert Path(cls.db.engine.url.database).resolve() == cls.database.resolve()

    @classmethod
    def tearDownClass(cls):
        with cls.app.app_context():
            cls.db.session.remove()
            cls.db.engine.dispose()
        assert cls.database.resolve().parent == Path(__file__).resolve().parent
        cls.database.unlink()

    def setUp(self):
        with self.app.app_context():
            self.db.session.remove()
            self.Favorite.query.delete()
            self.User.query.delete()
            self.db.session.commit()
        self.client = self.app.test_client()

    def token(self, client=None):
        client = client or self.client
        response = client.get("/login")
        return re.search(rb'name="csrf_token" value="([^"]+)"', response.data)[1].decode()

    def post(self, path, data=None, client=None):
        client = client or self.client
        return client.post(path, data={**(data or {}), "csrf_token": self.token(client)})

    def signup(self, email="david@example.com", client=None):
        return self.post("/signup", {"email": email, "password": "Surf-pass-123",
                                   "confirm": "Surf-pass-123"}, client)

    def test_signup_hash_and_session(self):
        with self.client.session_transaction() as session:
            session["old_state"] = "discard"
        old_token = self.token()
        response = self.signup(" David@Example.com ")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.location, "/")
        with self.app.app_context():
            user = self.User.query.one()
            self.assertEqual(user.email, "david@example.com")
            self.assertTrue(user.password_hash.startswith("scrypt:"))
            self.assertTrue(check_password_hash(user.password_hash, "Surf-pass-123"))
        with self.client.session_transaction() as session:
            self.assertIsInstance(session["user_id"], int)
            self.assertNotIn("old_state", session)
            self.assertNotIn("password", session)
        self.assertNotEqual(old_token, self.token())

    def test_signup_validation(self):
        cases = [
            ({"email": ""}, b"Email is required"),
            ({"email": "a..b@example.com"}, b"valid email"),
            ({"email": "a@example..com"}, b"valid email"),
            ({"email": "a@-example.com"}, b"valid email"),
            ({"email": "a@example.com\ninvalid"}, b"valid email"),
            ({"email": "a" * 65 + "@example.com"}, b"valid email"),
            ({"password": ""}, b"Password is required"),
            ({"password": "12345", "confirm": "12345"}, b"at least 6"),
            ({"confirm": ""}, b"confirmation is required"),
            ({"confirm": "different"}, b"Passwords do not match"),
        ]
        for overrides, message in cases:
            with self.subTest(overrides=overrides):
                data = {"email": "valid@example.com", "password": "secret123",
                        "confirm": "secret123", **overrides}
                response = self.post("/signup", data)
                self.assertEqual(response.status_code, 200)
                self.assertIn(message, response.data)
                self.assertNotIn(b'value="secret123"', response.data)
        with self.app.app_context():
            self.assertEqual(self.User.query.count(), 0)

    def test_duplicate_email_normalization(self):
        self.signup()
        response = self.signup(" DAVID@EXAMPLE.COM ")
        self.assertIn(b"already exists", response.data)
        with self.app.app_context():
            self.assertEqual(self.User.query.count(), 1)

    def test_login_success_and_session_rotation(self):
        self.signup()
        self.post("/logout")
        old_token = self.token()
        with self.client.session_transaction() as session:
            session["old_state"] = "discard"
        response = self.post("/login", {"email": " DAVID@EXAMPLE.COM ",
                                        "password": "Surf-pass-123"})
        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as session:
            self.assertIn("user_id", session)
            self.assertNotIn("old_state", session)
        self.assertNotEqual(old_token, self.token())

    def test_login_invalid_credentials_and_validation(self):
        self.signup()
        self.post("/logout")
        for email, password, message in [
                ("david@example.com", "wrong", b"Invalid email or password"),
                ("missing@example.com", "wrong", b"Invalid email or password"),
                ("", "", b"Email is required"),
                ("invalid", "test", b"valid email"),
                ("david@example.com", "", b"Password is required")]:
            with self.subTest(email=email, password=password):
                response = self.post("/login", {"email": email, "password": password})
                self.assertEqual(response.status_code, 200)
                self.assertIn(message, response.data)
                with self.client.session_transaction() as session:
                    self.assertNotIn("user_id", session)

    def test_logout_post_only_clears_session(self):
        self.signup()
        self.assertEqual(self.client.get("/logout").status_code, 405)
        response = self.post("/logout")
        self.assertEqual(response.location, "/")
        with self.client.session_transaction() as session:
            self.assertEqual(dict(session), {
                "_flashes": [("message", "You have been logged out.")]})
        self.assertEqual(self.client.get("/favorites").location, "/login")

    def test_csrf_all_post_routes(self):
        self.signup()
        for path in ("/signup", "/login", "/logout", "/favorites/add", "/favorites/remove"):
            for token in (None, "invalid", "\u2603"):
                with self.subTest(path=path, token=token):
                    data = {"spot_key": "batroun"}
                    if token is not None:
                        data["csrf_token"] = token
                    self.assertEqual(self.client.post(path, data=data).status_code, 400)
        with self.app.app_context():
            self.assertEqual(self.User.query.count(), 1)
            self.assertEqual(self.Favorite.query.count(), 0)
        with self.client.session_transaction() as session:
            self.assertIn("user_id", session)

    def test_csrf_other_session_and_stale_token(self):
        old_token = self.token()
        self.signup()
        other = self.app.test_client()
        for token in (old_token, self.token(other)):
            self.assertEqual(self.client.post("/favorites/add", data={
                "spot_key": "batroun", "csrf_token": token}).status_code, 400)

    def test_anonymous_authorization(self):
        self.assertEqual(self.client.get("/favorites").location, "/login")
        for path in ("/favorites/add", "/favorites/remove", "/logout"):
            self.assertEqual(self.post(path, {"spot_key": "batroun"}).location, "/login")

    def test_stale_and_malformed_session_authorization(self):
        for user_id in (99999, "1", [1], {"id": 1}, True, -1, 2 ** 100):
            for path in ("/favorites", "/favorites/add", "/favorites/remove"):
                with self.subTest(user_id=user_id, path=path):
                    token = self.token()
                    with self.client.session_transaction() as session:
                        session["user_id"] = user_id
                    response = (self.client.get(path) if path == "/favorites" else
                                self.client.post(path, data={"spot_key": "batroun", "csrf_token": token}))
                    self.assertEqual(response.location, "/login")

    def test_favorite_add_list_reopen_remove(self):
        self.signup()
        self.assertIn(b"Your surf list is waiting!", self.client.get("/favorites").data)
        response = self.post("/favorites/add", {"spot_key": " BATROUN ", "spot_name": "Forged"})
        self.assertEqual(response.location, "/favorites")
        with self.app.app_context():
            item = self.Favorite.query.one()
            self.assertEqual((item.spot_key, item.spot_name), ("batroun", "Batroun"))
        page = self.client.get("/favorites")
        self.assertIn(b'href="/forecast/batroun"', page.data)
        with patch.object(self.module.api_client, "get_spot_forecast", return_value={
                "ok": True, "spot": "Batroun", "days": []}) as forecast:
            self.assertIn(b"Remove from favorites", self.client.get("/forecast/batroun").data)
            forecast.assert_called_once_with("batroun")
        self.post("/favorites/remove", {"spot_key": "batroun"})
        self.post("/favorites/remove", {"spot_key": "batroun"})
        self.assertIn(b"Your surf list is waiting!", self.client.get("/favorites").data)

    def test_duplicate_favorites(self):
        self.signup()
        for key in ("batroun", " BATROUN ", "batroun"):
            self.assertEqual(self.post("/favorites/add", {"spot_key": key}).status_code, 302)
        with self.app.app_context():
            self.assertEqual(self.Favorite.query.count(), 1)

    def test_spot_validation(self):
        self.signup()
        for path in ("/favorites/add", "/favorites/remove"):
            for key in ("", "unknown", "../batroun", "<script>"):
                with self.subTest(path=path, key=key):
                    self.assertEqual(self.post(path, {"spot_key": key}).status_code, 400)
        with self.app.app_context():
            self.assertEqual(self.Favorite.query.count(), 0)

    def test_cross_user_isolation(self):
        self.signup()
        self.post("/favorites/add", {"spot_key": "batroun"})
        with self.client.session_transaction() as session:
            first_id = session["user_id"]
        other = self.app.test_client()
        self.signup("other@example.com", other)
        self.assertNotIn(b'href="/forecast/batroun"', other.get("/favorites").data)
        self.post("/favorites/remove", {"spot_key": "batroun", "user_id": first_id}, other)
        self.assertIn(b'href="/forecast/batroun"', self.client.get("/favorites").data)
        self.post("/favorites/add", {"spot_key": "batroun", "user_id": first_id}, other)
        with self.app.app_context():
            self.assertEqual(self.Favorite.query.count(), 2)
            self.assertEqual(len({f.user_id for f in self.Favorite.query.all()}), 2)
        self.post("/favorites/remove", {"spot_key": "batroun", "user_id": first_id}, other)
        with self.app.app_context():
            self.assertEqual(self.Favorite.query.one().user_id, first_id)

    def test_redirect_allowlist(self):
        self.signup()
        for path in ("/favorites/add", "/favorites/remove"):
            for target in ("https://evil.example", "//evil.example", "/\\evil.example",
                           "/login", "/forecast/unknown", "javascript:alert(1)"):
                with self.subTest(path=path, target=target):
                    self.assertEqual(self.post(path, {"spot_key": "batroun", "next": target}).location,
                                     "/favorites")
            self.assertEqual(self.post(path, {"spot_key": "batroun", "next": "/forecast/batroun"}).location,
                             "/forecast/batroun")

    def test_database_constraints(self):
        self.signup()
        self.post("/favorites/add", {"spot_key": "batroun"})
        with self.app.app_context():
            user = self.User.query.one()
            duplicate = self.User(email=user.email, password_hash="unused")
            favorite = self.Favorite(user_id=user.id, spot_key="batroun")
            orphan = self.Favorite(user_id=99999, spot_key="batroun")
            for record in (duplicate, favorite, orphan):
                self.db.session.add(record)
                with self.assertRaises(IntegrityError):
                    self.db.session.commit()
                self.db.session.rollback()

    def test_database_persistence(self):
        self.signup()
        self.post("/favorites/add", {"spot_key": "batroun"})
        with self.app.app_context():
            self.db.session.remove()
            self.db.engine.dispose()
        with closing(sqlite3.connect(self.database)) as connection:
            self.assertEqual(connection.execute("SELECT email FROM user").fetchall(), [("david@example.com",)])
            self.assertEqual(connection.execute("SELECT spot_key FROM favorite").fetchall(), [("batroun",)])
        other = self.app.test_client()
        self.assertEqual(self.post("/login", {"email": "david@example.com", "password": "Surf-pass-123"}, other).status_code, 302)
        self.assertIn(b'href="/forecast/batroun"', other.get("/favorites").data)

    def test_integrity_error_rollbacks(self):
        with patch.object(self.db.session, "commit", side_effect=IntegrityError("test", {}, Exception())):
            self.assertIn(b"already exists", self.signup().data)
        self.assertEqual(self.signup().status_code, 302)
        with patch.object(self.db.session, "commit", side_effect=IntegrityError("test", {}, Exception())):
            self.assertEqual(self.post("/favorites/add", {"spot_key": "batroun"}).status_code, 302)
        self.post("/favorites/add", {"spot_key": "batroun"})
        with self.app.app_context():
            self.assertEqual(self.User.query.count(), 1)
            self.assertEqual(self.Favorite.query.count(), 1)

    def test_forms_have_csrf_tokens(self):
        for path in ("/signup", "/login"):
            self.assertIn(b'name="csrf_token"', self.client.get(path).data)
        self.signup()
        with patch.object(self.module.api_client, "get_spot_forecast", return_value={
                "ok": True, "spot": "Batroun", "days": []}):
            for saved in (False, True):
                if saved:
                    self.post("/favorites/add", {"spot_key": "batroun"})
                for path in ("/", "/favorites", "/forecast/batroun"):
                    forms = re.findall(rb"<form\b.*?</form>", self.client.get(path).data, re.S)
                    self.assertTrue(forms)
                    for form in forms:
                        self.assertIn(b'method="post"', form)
                        self.assertIn(b'name="csrf_token"', form)

    def test_session_cookie_and_tampering(self):
        response = self.client.get("/login")
        cookie = response.headers["Set-Cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Lax", cookie)
        self.signup()
        self.client.set_cookie("session", "forged-session-cookie")
        self.assertEqual(self.client.get("/favorites").location, "/login")

    def test_public_route_regressions(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        for key, spot in self.module.api_client.SPOTS.items():
            self.assertIn(spot["name"].encode(), response.data)
            with patch.object(self.module.api_client, "get_spot_forecast", return_value={
                    "ok": True, "spot": spot["name"], "days": []}) as forecast:
                page = self.client.get("/forecast/" + key)
                self.assertEqual(page.status_code, 200)
                self.assertIn(spot["name"].encode(), page.data)
                self.assertIn(b"Log in to save this spot", page.data)
                forecast.assert_called_once_with(key)
        with patch.object(self.module.api_client, "get_spot_forecast") as forecast:
            self.assertEqual(self.client.get("/forecast/invalid").status_code, 404)
            forecast.assert_not_called()
        with patch.object(self.module.api_client, "get_spot_forecast", return_value={
                "ok": False, "error": "Forecast service is unavailable. Try again later."}):
            self.assertIn(b"Forecast service is unavailable", self.client.get("/forecast/batroun").data)
        with self.client.get("/static/style.css") as stylesheet:
            self.assertEqual(stylesheet.status_code, 200)
        self.assertEqual(self.client.get("/missing").status_code, 404)


if __name__ == "__main__":
    unittest.main()
