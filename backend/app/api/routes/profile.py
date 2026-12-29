from fastapi import APIRouter

from app.api.deps import CurrentUser, Db
from app.schemas.profile import ProfileIn, ProfileOut
from app.services import profile

router = APIRouter(prefix="/profile", tags=["Profile"])


@router.get("")
def read_profile(user: CurrentUser) -> ProfileOut:
    return ProfileOut.model_validate(user)


@router.put("")
def update_profile(data: ProfileIn, user: CurrentUser, db: Db) -> ProfileOut:
    return ProfileOut.model_validate(profile.update(db, user, data))
