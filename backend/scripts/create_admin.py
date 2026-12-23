from getpass import getpass

from pydantic import EmailStr, TypeAdapter
from sqlalchemy import func, select

from app.core.security import hash_password
from app.database.session import SessionLocal
from app.models.user import User


def main():
    with SessionLocal() as db:
        count = db.scalar(select(func.count()).select_from(User))

        if count:
            raise SystemExit(
                "[ERROR] Initial administrator setup already completed."
            )

    name = input("Administrator name: ").strip()

    if not 2 <= len(name) <= 150:
        raise SystemExit("[ERROR] Invalid name.")

    email = str(
        TypeAdapter(EmailStr).validate_python(
            input("Administrator email: ").strip()
        )
    ).casefold()

    password = getpass("Create password (15+ characters): ")

    if password != getpass("Confirm password: "):
        raise SystemExit("[ERROR] Passwords do not match.")

    stored_hash = hash_password(password)

    with SessionLocal.begin() as db:
        if db.scalar(select(func.count()).select_from(User)):
            raise SystemExit("[ERROR] Administrator setup already completed.")

        db.add(
            User(
                name=name,
                email=email,
                password_hash=stored_hash,
                role="administrator",
                team="Security",
                status="active",
            )
        )

    print("[PASS] Administrator account created.")


if __name__ == "__main__":
    main()
