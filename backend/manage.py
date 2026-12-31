"""Local administrator CLI. Run from the repository root."""
import argparse
import getpass
from .security import create_user, issue_account_code, reset_password

def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create-user")
    create.add_argument("username")
    create.add_argument("--role", choices=["admin","analyst","viewer"], default="admin")
    reset = sub.add_parser("reset-password")
    reset.add_argument("username")
    code = sub.add_parser("issue-code")
    code.add_argument("username")
    code.add_argument("--purpose", choices=["register","reset"], required=True)
    code.add_argument("--role", choices=["admin","analyst","viewer"], default="viewer")
    args = parser.parse_args()
    try:
        if args.command == "issue-code":
            token = issue_account_code(args.username,args.purpose,args.role)
            print("Single-use authorization code (expires in 15 minutes):")
            print(token)
            return
        password = getpass.getpass("Password (12+ characters): ")
        if password != getpass.getpass("Confirm password: "):
            parser.error("Passwords do not match")
        if args.command == "create-user":
            create_user(args.username,password,args.role)
            print("User created.")
        else:
            reset_password(args.username,password)
            print("Password replaced; old sessions revoked.")
    except ValueError as exc:
        parser.error(str(exc))

if __name__ == "__main__":
    main()
