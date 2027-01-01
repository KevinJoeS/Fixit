import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field

from app.schemas.common import ApiModel, OutModel, Stamped
from app.schemas.device import AlertOut, ImageOut

SessionStatus = Literal["in_progress", "completed", "safety_stopped"]
FaultStatus = Literal["possible", "supported", "less_likely", "ruled_out", "unknown", "professional_inspection"]


class StartDiagnosisIn(ApiModel):
    device_id: uuid.UUID
    description: Annotated[str, Field(min_length=5, max_length=2000)]
    image_ids: Annotated[list[uuid.UUID], Field(max_length=20)] = []
    # Consent for this check only: the description may be sent to an online language model.
    allow_online: bool = False


class AnswerIn(ApiModel):
    question_key: Annotated[str, Field(max_length=80)]
    values: Annotated[list[Annotated[str, Field(max_length=80)]], Field(min_length=1, max_length=20)]


class ExplainIn(ApiModel):
    message: Annotated[str, Field(min_length=2, max_length=500)]


class ExplainOut(OutModel):
    text: str
    method: Literal["llm", "rules"]
    safety_stopped: bool = False


class OptionOut(OutModel):
    value: str
    label: str
    group: str | None = None


class QuestionOut(OutModel):
    key: str
    text: str
    help: str | None
    kind: Literal["single", "multiple"]
    options: list[OptionOut]
    reason: str | None
    values: list[str]
    answer: str | None
    source: Literal["user", "description", "device"] | None
    quote: str | None


class SymptomOut(OutModel):
    label: str
    quote: str


class ProblemOut(OutModel):
    description: str
    key: str | None
    title: str | None
    group: str | None
    symptoms: list[SymptomOut]
    extraction_method: Literal["llm", "rules"]
    extraction_note: str | None


class EvidenceOut(OutModel):
    direction: Literal["supports", "weakens", "rules_out"]
    strength: int
    statement: str
    source: Literal["answer", "photo"]


class FaultOut(OutModel):
    key: str
    name: str
    part: str | None = None
    status: FaultStatus
    # False for damage that a photo shows but that is no known cause of the reported problem.
    explains_problem: bool = True
    evidence: list[EvidenceOut]
    uncertainties: list[str]
    next_steps: list[str]
    repair: str
    cost: Literal["free", "part", "service"]


class DeviceRef(OutModel):
    id: uuid.UUID
    name: str
    category: str


class SessionSummary(Stamped):
    status: SessionStatus
    finished_at: datetime | None
    device: DeviceRef
    problem_title: str | None
    description: str


class SessionOut(Stamped):
    status: SessionStatus
    finished_at: datetime | None
    device: DeviceRef
    problem: ProblemOut
    answered: list[QuestionOut]
    current_question: QuestionOut | None
    # None while the problem is still open, because every problem has its own questions.
    questions_left_at_most: int | None
    faults: list[FaultOut]
    alerts: list[AlertOut]
    missing_information: list[str]
    images: list[ImageOut]
    assistant_available: bool


class StepOut(OutModel):
    text: str
    fault: str | None
    who: Literal["you", "technician"]


class ResultsOut(OutModel):
    session: SessionOut
    final: bool
    summary: str
    summary_method: Literal["llm", "rules"]
    steps: list[StepOut]
    technician_questions: list[str]
    uncertainties: list[str]
    disclaimer: str
