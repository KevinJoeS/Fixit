"""The one local profile that owns all data. FixIt has no sign-in."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User
from app.schemas.profile import ProfileIn


def current(db: Session) -> User:
    """A database from the time when FixIt had accounts can hold several. The newest one is used."""
    user = db.scalar(select(User).order_by(User.created_at.desc()).limit(1))
    if user is None:
        user = User(name="", currency="USD")
        db.add(user)
        db.flush()
    return user


def update(db: Session, user: User, data: ProfileIn) -> User:
    user.name, user.currency = data.name, data.currency
    db.flush()
    return user
