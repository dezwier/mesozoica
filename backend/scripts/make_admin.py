"""Make an email an admin.

If a user has that email, they become admin. Otherwise an admin user is
created without a Firebase uid; the first sign-in with that verified email
claims it (shared account spec).

    cd backend && railway run python -m scripts.make_admin someone@example.com
"""

from __future__ import annotations

import sys

from sqlalchemy import func
from sqlmodel import Session, select

from app.core.database import engine
from app.features.accounts.models.user import User


def make_admin(session: Session, email: str) -> tuple[User, bool]:
    """Returns the user and whether it was created."""
    email = email.strip().lower()
    user = session.exec(select(User).where(func.lower(User.email) == email)).first()
    created = user is None
    if user is None:
        base = email.split("@")[0].replace(".", "_")[:30] or "admin"
        username, n = base, 0
        while session.exec(select(User).where(User.username == username)).first():
            n += 1
            username = f"{base}{n}"
        user = User(username=username, email=email, display_name=base)
    user.is_admin = True
    session.add(user)
    session.commit()
    session.refresh(user)
    return user, created


def main() -> None:
    if len(sys.argv) != 2 or "@" not in sys.argv[1]:
        raise SystemExit("usage: python -m scripts.make_admin EMAIL")
    with Session(engine) as session:
        user, created = make_admin(session, sys.argv[1])
    action = "Created admin" if created else "Made admin"
    print(f"{action}: id={user.id} username={user.username} email={user.email}")


if __name__ == "__main__":
    main()
