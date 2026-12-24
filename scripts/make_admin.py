"""Gives a player access to the review list for reports.

Usage, from the project folder:  python scripts/make_admin.py USERNAME [--remove]
"""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import func  # noqa: E402

from database import SessionLocal  # noqa: E402
import models  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("username")
    parser.add_argument("--remove", action="store_true", help="take the access away")
    options = parser.parse_args()
    with SessionLocal() as db:
        user = db.query(models.Usuario).filter(func.lower(models.Usuario.username) == options.username.lower()).first()
        if not user:
            raise SystemExit(f"There is no player called {options.username}.")
        user.is_admin = not options.remove
        db.commit()
        print(f"{user.username} is {'now' if user.is_admin else 'no longer'} an administrator.")


if __name__ == "__main__":
    main()
