import sys

from app import app
from models import db, User


def main():
    if len(sys.argv) != 2:
        print("Usage: py make_admin.py <email>")
        return 1

    with app.app_context():
        user = User.query.filter_by(email=sys.argv[1]).first()
        if user is None:
            print(f"No user found with email {sys.argv[1]}")
            return 1

        user.role = "admin"
        db.session.commit()
        print(f"{user.email} is now an admin.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
