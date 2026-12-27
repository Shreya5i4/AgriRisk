"""Create an administrator or promote an existing account.

Create with an interactive password prompt: python -m app.services.manage_admin --create EMAIL
Promote an account that already exists: python -m app.services.manage_admin EMAIL
"""
import getpass
import sys

from app.services.auth_store import AuthStore
from app.services.errors import AppServiceError


def _grant_admin(store: AuthStore, email: str) -> None:
    with store._connection() as db:
        cursor = db.execute("UPDATE auth_users SET role='admin' WHERE email=?", (email,))
        if cursor.rowcount == 0:
            raise AppServiceError("No account found for that email.", status_code=404, code="user_not_found")


def _create_admin(store: AuthStore, email_arg: str) -> str:
    full_name = input("Administrator full name: ").strip()
    email = store.normalize_email(email_arg)
    password = getpass.getpass("Choose a password (12+ characters): ")
    confirmation = getpass.getpass("Confirm password: ")
    if password != confirmation:
        raise SystemExit("Passwords did not match; no account was created.")
    if len(password) < 12:
        raise SystemExit("Password must contain at least 12 characters; no account was created.")
    _, registration_token = store.register(full_name, email, password)
    store.delete_session(registration_token)
    _grant_admin(store, email)
    return email


def main() -> None:
    store = AuthStore()
    store.initialize()
    if len(sys.argv) == 3 and sys.argv[1] == "--create":
        email = _create_admin(store, sys.argv[2])
    elif len(sys.argv) == 2:
        email = store.normalize_email(sys.argv[1])
        _grant_admin(store, email)
    else:
        raise SystemExit(
            "Usage:\n  python -m app.services.manage_admin --create EMAIL\n"
            "  python -m app.services.manage_admin EMAIL"
        )
    print(f"Administrator account ready for {email}. Sign in at the AgriRisk login page.")


if __name__ == "__main__":
    main()
