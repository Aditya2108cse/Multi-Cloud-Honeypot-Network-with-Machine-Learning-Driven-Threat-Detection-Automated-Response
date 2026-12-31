"""Local administrator CLI. Run from repo root: python -m backend.manage create-user."""
import argparse
import getpass
from .security import create_user


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create-user")
    create.add_argument("username")
    create.add_argument("--role", choices=["admin","analyst","viewer"], default="admin")
    args = parser.parse_args()
    password = getpass.getpass("Password (12+ characters): ")
    if password != getpass.getpass("Confirm password: "):
        parser.error("Passwords do not match")
    try:
        create_user(args.username, password, args.role)
    except ValueError as exc:
        parser.error(str(exc))
    print("User created.")


if __name__ == "__main__":
    main()
