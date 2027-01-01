import uuid

from fastapi import APIRouter, status

from app.api.deps import Assessments, CurrentUser, Diagnosis
from app.schemas.diagnosis import (
    AnswerIn,
    ExplainIn,
    ExplainOut,
    ResultsOut,
    SessionOut,
    SessionSummary,
    StartDiagnosisIn,
)
from app.schemas.repair import AssessmentOut
from app.services.repairability.service import to_out as assessment_out

router = APIRouter(prefix="/diagnosis", tags=["Troubleshooting"])


@router.get("")
def list_sessions(user: CurrentUser, diagnosis: Diagnosis, device_id: uuid.UUID | None = None) -> list[SessionSummary]:
    return [diagnosis.summary_out(session) for session in diagnosis.list_for(user, device_id)]


@router.post("/start", status_code=status.HTTP_201_CREATED)
def start(data: StartDiagnosisIn, user: CurrentUser, diagnosis: Diagnosis) -> SessionOut:
    session = diagnosis.start(user, data.device_id, data.description, data.image_ids, allow_online=data.allow_online)
    return diagnosis.to_out(session)


@router.get("/{session_id}")
def get_session(session_id: uuid.UUID, user: CurrentUser, diagnosis: Diagnosis) -> SessionOut:
    return diagnosis.to_out(diagnosis.get(user, session_id))


@router.post("/{session_id}/answer")
def answer(session_id: uuid.UUID, data: AnswerIn, user: CurrentUser, diagnosis: Diagnosis) -> SessionOut:
    """Answers the open question, or changes an earlier answer."""
    return diagnosis.to_out(diagnosis.answer(user, session_id, data.question_key, data.values))


@router.post("/{session_id}/explain")
def explain(session_id: uuid.UUID, data: ExplainIn, user: CurrentUser, diagnosis: Diagnosis) -> ExplainOut:
    """Explains the open question. It never adds steps or changes the assessment."""
    return diagnosis.explain(user, session_id, data.message)


@router.post("/{session_id}/finish")
def finish(session_id: uuid.UUID, user: CurrentUser, diagnosis: Diagnosis) -> SessionOut:
    """Stops the questions and assesses the evidence gathered so far."""
    return diagnosis.to_out(diagnosis.finish_early(user, session_id))


@router.get("/{session_id}/results")
def results(session_id: uuid.UUID, user: CurrentUser, diagnosis: Diagnosis) -> ResultsOut:
    return diagnosis.results(diagnosis.get(user, session_id))


@router.get("/{session_id}/assessment")
def latest_assessment(
    session_id: uuid.UUID, user: CurrentUser, diagnosis: Diagnosis, assessments: Assessments
) -> AssessmentOut | None:
    diagnosis.get(user, session_id)
    latest = assessments.latest(user, session_id)
    return assessment_out(latest) if latest else None
