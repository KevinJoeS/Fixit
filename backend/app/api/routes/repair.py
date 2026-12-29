import uuid

from fastapi import APIRouter, status

from app.api.deps import Assessments, CurrentUser
from app.schemas.repair import AssessmentIn, AssessmentOut, AssessmentResult
from app.services.repairability.service import to_out

router = APIRouter(prefix="/repair-assessment", tags=["Repairability"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_assessment(data: AssessmentIn, user: CurrentUser, assessments: Assessments) -> AssessmentOut:
    return to_out(assessments.create(user, data))


@router.post("/preview")
def preview_assessment(data: AssessmentIn, user: CurrentUser, assessments: Assessments) -> AssessmentResult:
    """Works out the result for the given inputs without saving it."""
    return assessments.evaluate(user, data)[1]


@router.get("/{assessment_id}")
def get_assessment(assessment_id: uuid.UUID, user: CurrentUser, assessments: Assessments) -> AssessmentOut:
    return to_out(assessments.get(user, assessment_id))
