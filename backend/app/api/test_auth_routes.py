from pathlib import Path
import tempfile
import unittest

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app


class AuthRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.settings = get_settings()
        self.previous_auth_database = self.settings.auth_database_path
        self.settings.auth_database_path = Path(self.temporary_directory.name) / "accounts.sqlite3"
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.client.close()
        self.settings.auth_database_path = self.previous_auth_database
        self.temporary_directory.cleanup()

    def test_register_creates_account_and_http_only_session(self) -> None:
        response = self.client.post("/api/auth/register", json={
            "full_name": "  Green  Valley ",
            "email": "  USER@example.test ",
            "password": "this-is-a-long-test-password",
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["user"]["full_name"], "Green Valley")
        self.assertEqual(response.json()["user"]["email"], "user@example.test")
        self.assertIn("httponly", response.headers["set-cookie"].casefold())
        self.assertEqual(self.client.get("/api/auth/me").json()["user"]["email"], "user@example.test")

    def test_duplicate_email_is_rejected(self) -> None:
        payload = {"full_name": "First User", "email": "same@example.test", "password": "this-is-a-long-test-password"}
        self.assertEqual(self.client.post("/api/auth/register", json=payload).status_code, 201)
        response = self.client.post("/api/auth/register", json=payload)
        self.assertEqual(response.status_code, 409)

    def test_wrong_password_is_rejected_and_session_can_be_revoked(self) -> None:
        self.client.post("/api/auth/register", json={
            "full_name": "Account User",
            "email": "user@example.test",
            "password": "this-is-a-long-test-password",
        })
        bad_login = self.client.post("/api/auth/login", json={"email": "user@example.test", "password": "wrong"})
        self.assertEqual(bad_login.status_code, 401)
        self.assertEqual(self.client.post("/api/auth/logout").status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    def test_login_restores_a_valid_session(self) -> None:
        payload = {
            "full_name": "Account User",
            "email": "user@example.test",
            "password": "this-is-a-long-test-password",
        }
        self.client.post("/api/auth/register", json=payload)
        self.client.post("/api/auth/logout")
        response = self.client.post("/api/auth/login", json={"email": payload["email"], "password": payload["password"]})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)

    def test_assessment_api_requires_login(self) -> None:
        self.assertEqual(self.client.post("/api/assessment", json={}).status_code, 401)
        self.assertEqual(self.client.get("/api/health").status_code, 200)


if __name__ == "__main__":
    unittest.main()
