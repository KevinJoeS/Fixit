from fastapi import APIRouter

from app.api.deps import CurrentUser, Db, Diagnosis
from app.schemas.repair import DashboardSummary, ImpactOut
from app.services import dashboard

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary")
def summary(user: CurrentUser, db: Db, diagnosis: Diagnosis) -> DashboardSummary:
    return dashboard.summary(db, user, diagnosis)


@router.get("/impact")
def impact(user: CurrentUser, db: Db) -> ImpactOut:
    return dashboard.impact(db, user)
