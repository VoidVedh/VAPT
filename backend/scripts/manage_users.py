import argparse

from getpass import getpass

from pydantic import EmailStr, TypeAdapter
from sqlalchemy import delete, select

from app.database.session import SessionLocal
from app.core.security import hash_password
from app.models.user import User
from app.models.auth_session import AuthSession


ROLES = (
    "pentester",
    "developer",
    "approver",
    "management",
)


def read_password():
    password = getpass("New password (15+ characters): ")

    if password != getpass("Confirm password: "):
        raise SystemExit("[ERROR] Passwords do not match.")

    return hash_password(password)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "action",
        choices=["create", "list", "reset-password"],
    )

    args = parser.parse_args()

    if args.action == "list":
        with SessionLocal() as db:
            for user in db.scalars(select(User)).all():
                print(user.name, "|", user.role, "|", user.status)
        return

    email = str(
        TypeAdapter(EmailStr).validate_python(
            input("User email: ").strip()
        )
    ).casefold()

    if args.action == "create":
        name = input("Full name: ").strip()
        role = input(f"Role {ROLES}: ").strip()
        team = input("Team: ").strip()

        if role not in ROLES:
            raise SystemExit("[ERROR] Unsupported role.")

        if not 2 <= len(name) <= 150 or len(team) > 100:
            raise SystemExit("[ERROR] Invalid user details.")

        password_hash = read_password()

        with SessionLocal.begin() as db:
            if db.scalar(select(User).where(User.email == email)):
                raise SystemExit("[ERROR] Account already exists.")

            db.add(User(
                name=name,
                email=email,
                password_hash=password_hash,
                role=role,
                team=team,
                status="active",
            ))

        print("[PASS] User created.")

    elif args.action == "reset-password":
        password_hash = read_password()

        with SessionLocal.begin() as db:
            user = db.scalar(
                select(User).where(User.email == email)
            )

            if not user:
                raise SystemExit("[ERROR] User not found.")

            user.password_hash = password_hash

            db.execute(
                delete(AuthSession).where(
                    AuthSession.user_id == user.id
                )
            )

        print("[PASS] Password reset and previous sessions revoked.")


if __name__ == "__main__":
    main()
