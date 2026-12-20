import getpass
import sys

from .bootstrap import create_admin
from .database import SessionLocal
from .migrate import run_migrations


def main() -> None:
    run_migrations()
    email = input("Administrator email: ").strip()
    name = input("Display name [Owner]: ").strip() or "Owner"
    pw = getpass.getpass("Password (12+ characters, letters and numbers): ")
    if pw != getpass.getpass("Repeat password: "):
        sys.exit("Passwords do not match.")
    with SessionLocal() as db:
        try:
            create_admin(db, email, pw, name)
        except Exception as exc:
            sys.exit(f"Could not create administrator: {exc}")
    print("Administrator created. Sign in at /owner-console")


if __name__ == "__main__":
    main()
