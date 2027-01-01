"""Runs a diagnostic session: stores what the engines decide and keeps the safety engine in front."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.llm import LanguageModel
from app.core.errors import Conflict, InvalidInput, NotFound
from app.diagnostic_rules.loader import UNSURE, CategoryRules, ProblemDefinition, Question, get_categories
from app.models import (
    Device,
    DeviceImage,
    DiagnosticEvidence,
    DiagnosticQuestion,
    DiagnosticSession,
    PossibleFault,
    Problem,
    SafetyAlert,
    User,
    UserAnswer,
)
from app.schemas.device import AlertOut
from app.schemas.diagnosis import (
    DeviceRef,
    EvidenceOut,
    ExplainOut,
    FaultOut,
    ProblemOut,
    QuestionOut,
    ResultsOut,
    SessionOut,
    SessionSummary,
    StepOut,
)
from app.services import devices, images
from app.services.safety.alerts import raise_alerts
from app.services.safety.engine import NONE_VALUE, SafetyEngine, SafetyHit
from app.services.troubleshooting import narration
from app.services.troubleshooting.engine import DiagnosticEngine, FaultState
from app.services.troubleshooting.extraction import EarlyAnswer, answers_from_device, extract
from app.services.troubleshooting.rule_store import active_rule_ids

SELECT_PROBLEM = "select_problem"
NOT_LISTED = "not_listed"
DISCLAIMER = (
    "This is an AI-assisted preliminary assessment based on your answers and photos. "
    "It is not a certified technician's diagnosis."
)


class DiagnosisService:
    def __init__(self, db: Session, safety: SafetyEngine, model: LanguageModel | None):
        self.db = db
        self.safety = safety
        self.model = model
        # An online model reads the description if the user agreed, and nothing else.
        self.local_model = None if model and model.online else model

    # Loading

    def get(self, user: User, session_id: uuid.UUID, *, lock: bool = False) -> DiagnosticSession:
        query = select(DiagnosticSession).where(
            DiagnosticSession.id == session_id, DiagnosticSession.user_id == user.id
        )
        session = self.db.scalar(query.with_for_update() if lock else query)
        if session is None:
            raise NotFound("This check does not exist. It may have been deleted.")
        return session

    def list_for(self, user: User, device_id: uuid.UUID | None = None, limit: int = 50) -> list[DiagnosticSession]:
        query = select(DiagnosticSession).where(DiagnosticSession.user_id == user.id)
        if device_id:
            query = query.where(DiagnosticSession.device_id == device_id)
        return list(self.db.scalars(query.order_by(DiagnosticSession.created_at.desc()).limit(limit)))

    @staticmethod
    def category(session: DiagnosticSession) -> CategoryRules:
        return get_categories()[session.device.category]

    def problem(self, session: DiagnosticSession) -> ProblemDefinition | None:
        return self.category(session).problems.get(session.problem.problem_key or "")

    @staticmethod
    def answers(session: DiagnosticSession) -> dict[str, list[str]]:
        return {q.question_key: q.answer.values for q in session.questions if q.answer}

    def states(self, session: DiagnosticSession) -> list[FaultState]:
        problem = self.problem(session)
        if problem is None:
            return []
        return DiagnosticEngine(self.category(session)).assess(
            problem,
            self.answers(session),
            images.evidence_from(session.images),
            finished=session.status != "in_progress",
        )

    def critical_conditions(self, session: DiagnosticSession) -> list[str]:
        """Critical alerts from this session, plus any still open on the device."""
        open_on_device = devices.open_alerts(self.db, [session.device_id])
        keys = [
            a.condition_key
            for a in [*session.alerts, *open_on_device]
            if a.severity == "critical" and not a.resolved_at
        ]
        return list(dict.fromkeys(keys))

    # Starting

    def start(
        self,
        user: User,
        device_id: uuid.UUID,
        description: str,
        image_ids: list[uuid.UUID],
        *,
        allow_online: bool = False,
    ) -> DiagnosticSession:
        device = devices.get(self.db, user, device_id)
        blocking = [a for a in devices.open_alerts(self.db, [device.id]) if a.severity == "critical"]
        if blocking:
            raise Conflict(
                f"This device has an open safety alert: {blocking[0].title.lower()}. "
                "Have it inspected, then confirm that on the device page before you start again.",
                code="open_safety_alert",
            )
        category = get_categories()[device.category]

        # The safety check reads the user's own words first, before any model does.
        hits = self.safety.check_text(description)
        model = self.model if allow_online else self.local_model
        extraction = extract(category, description, None if hits else model)
        if extraction.method == "llm":
            extraction.symptoms = [
                item for item in extraction.symptoms if self.safety.screen_observation(item["label"]) is None
            ]
        definition = category.problems.get(extraction.problem_key or "")
        early = {
            **answers_from_device(category, {row.key: row.value for row in device.specifications}),
            **extraction.answers,
        }
        problem = Problem(
            device_id=device.id,
            description=description,
            problem_key=definition.key if definition else None,
            group_key=definition.group if definition else None,
            symptoms=extraction.symptoms,
            candidates=extraction.candidates,
            early_answers={
                key: {"value": item.value, "source": item.source, "quote": item.quote} for key, item in early.items()
            },
            extraction_method=extraction.method,
            extraction_note=extraction.note,
        )
        session = DiagnosticSession(
            user_id=user.id, device_id=device.id, device=device, problem=problem, status="in_progress"
        )
        self.db.add(session)
        self.db.flush()
        self._attach_images(session, image_ids)
        if definition:
            # Kept as an answer like any other, so that the user can correct a wrong guess.
            row = self._ask_for_problem(session)
            row.answer = UserAnswer(values=[definition.key], source="description", quote=extraction.problem_quote)
            hits += self._apply_early_answers(session, definition)
        self._advance(session, hits)
        return session

    def _attach_images(self, session: DiagnosticSession, image_ids: list[uuid.UUID]) -> None:
        if not image_ids:
            return
        wanted = set(image_ids)
        query = select(DeviceImage).where(DeviceImage.id.in_(wanted), DeviceImage.device_id == session.device_id)
        found = list(self.db.scalars(query))
        if len(found) != len(wanted):
            raise InvalidInput("One of the photos does not belong to this device. Reload the page and try again.")
        for image in found:
            image.session_id = session.id
        self.db.flush()
        self.db.refresh(session, ["images"])

    def _apply_early_answers(self, session: DiagnosticSession, definition: ProblemDefinition) -> list[SafetyHit]:
        """Uses facts the user or the device record already gave, so FixIt does not ask for them again."""
        category = self.category(session)
        answered = {question.question_key for question in session.questions}
        hits: list[SafetyHit] = []
        for key in definition.questions:
            stored = session.problem.early_answers.get(key)
            if not stored or key in answered:
                continue
            early = EarlyAnswer(**stored)
            row = self._add_question(session, category.questions[key], reason=None)
            row.answer = UserAnswer(values=[early.value], source=early.source, quote=early.quote)
            hits += self.safety.check_answer(key, [early.value])
        self.db.flush()
        return hits

    # Answering

    def answer(self, user: User, session_id: uuid.UUID, key: str, values: list[str]) -> DiagnosticSession:
        session = self.get(user, session_id, lock=True)
        if session.status == "safety_stopped":
            raise Conflict("This check was stopped for safety. Follow the safety steps instead.", code="safety_stopped")
        row = next((question for question in session.questions if question.question_key == key), None)
        if row is None:
            raise Conflict("This question is no longer open. Reload the page to see the current one.")
        values = self._validate(row, values)
        if row.answer:
            row.answer.values, row.answer.source, row.answer.quote = values, "user", None
        else:
            row.answer = UserAnswer(values=values, source="user")
        self.db.flush()

        hits = self.safety.check_answer(key, values)
        if key == self.safety.rules.screen.key and values == [NONE_VALUE]:
            self._close_cautions(session)
        if key == SELECT_PROBLEM:
            hits += self._choose_problem(session, values[0])
        session.status, session.finished_at = "in_progress", None
        self._advance(session, hits)
        return session

    @staticmethod
    def _validate(row: DiagnosticQuestion, values: list[str]) -> list[str]:
        values = list(dict.fromkeys(values))
        if any(value not in {option["value"] for option in row.options} for value in values):
            raise InvalidInput("Choose one of the listed answers.")
        if row.kind == "single" and len(values) != 1:
            raise InvalidInput("Choose one answer.")
        if len(values) > 1 and (NONE_VALUE in values or UNSURE in values):
            raise InvalidInput("'None of these' cannot be combined with another answer.")
        return values

    def _close_cautions(self, session: DiagnosticSession) -> None:
        for alert in self._open_cautions(session):
            alert.resolved_at = datetime.now(UTC)
            alert.resolution = "You checked the device and reported no danger signs."
        self.db.flush()

    def _choose_problem(self, session: DiagnosticSession, key: str) -> list[SafetyHit]:
        definition = self.category(session).problems.get(key)
        session.problem.problem_key = definition.key if definition else NOT_LISTED
        session.problem.group_key = definition.group if definition else None
        keep = {self.safety.rules.screen.key, SELECT_PROBLEM, *(definition.questions if definition else [])}
        for row in list(session.questions):
            if row.question_key not in keep:
                session.questions.remove(row)
        self.db.flush()
        return self._apply_early_answers(session, definition) if definition else []

    def finish_early(self, user: User, session_id: uuid.UUID) -> DiagnosticSession:
        session = self.get(user, session_id, lock=True)
        if session.status != "in_progress":
            return session
        if self.safety.rules.screen.key not in self.answers(session):
            raise Conflict("Answer the safety check first. It decides whether it is safe to go on.")
        if session.problem.problem_key is None:
            raise Conflict("Choose the closest problem first, so there is something to assess.")
        self._finish(session)
        return session

    # Flow

    def refresh(self, session: DiagnosticSession) -> None:
        """Re-runs the engines after new photo evidence. A stopped session stays stopped."""
        self.db.refresh(session, ["images", "alerts"])
        if session.status == "safety_stopped":
            return
        if session.status == "completed" and not self._open_cautions(session):
            self._finish(session, stopped=bool(self.critical_conditions(session)))
            return
        session.status, session.finished_at = "in_progress", None
        self._advance(session, [])

    def _advance(self, session: DiagnosticSession, hits: list[SafetyHit]) -> None:
        if hits:
            raise_alerts(
                self.db,
                hits,
                device_id=session.device_id,
                session_id=session.id,
                rule_ids=active_rule_ids(self.db, session.device.category),
            )
        self.db.refresh(session, ["alerts"])
        self._drop_open_question(session)
        if self.critical_conditions(session):
            self._finish(session, stopped=True)
            return
        reason = self.safety.screen_reason(session.problem.description)
        if cautions := self._open_cautions(session):
            # A photo may show a hazard that the user has not looked at yet, so the safety check comes back.
            self._drop_question(session, self.safety.rules.screen.key)
            reason = f"{cautions[0].title}. A photo may show it, so look at the device before you go on."
        answers = self.answers(session)
        if self.safety.rules.screen.key not in answers:
            self._add_question(session, self.safety.screen_question, reason=reason)
        elif session.problem.problem_key is None:
            self._ask_for_problem(session)
        elif (problem := self.problem(session)) is None:
            self._finish(session)
            return
        else:
            engine = DiagnosticEngine(self.category(session))
            upcoming = engine.next_question(problem, answers, images.evidence_from(session.images))
            if upcoming is None:
                self._finish(session)
                return
            self._add_question(session, upcoming.question, reason=upcoming.reason)
        self.db.flush()
        self._store_faults(session)

    def _open_cautions(self, session: DiagnosticSession) -> list[SafetyAlert]:
        return [a for a in devices.open_alerts(self.db, [session.device_id]) if a.severity == "caution"]

    def _drop_question(self, session: DiagnosticSession, key: str) -> None:
        for row in [question for question in session.questions if question.question_key == key]:
            session.questions.remove(row)
        self.db.flush()

    def _drop_open_question(self, session: DiagnosticSession) -> None:
        for row in [question for question in session.questions if question.answer is None]:
            session.questions.remove(row)
        self.db.flush()

    def _add_question(self, session: DiagnosticSession, question: Question, reason: str | None) -> DiagnosticQuestion:
        row = DiagnosticQuestion(
            question_key=question.key,
            rule_id=self._rule_ids(session).get(("question", question.key)),
            position=max((q.position for q in session.questions), default=-1) + 1,
            text=question.text,
            help_text=question.help,
            kind=question.kind,
            options=question.choices(),
            reason=reason,
        )
        session.questions.append(row)
        return row

    def _ask_for_problem(self, session: DiagnosticSession) -> DiagnosticQuestion:
        category = self.category(session)
        likely = [key for key in session.problem.candidates if key in category.problems]
        # The likely ones and "not listed" stand outside the groups, so that they are always in sight.
        options = [{"value": key, "label": category.problems[key].title, "group": None} for key in likely]
        for group, label in category.groups.items():
            options += [
                {"value": problem.key, "label": problem.title, "group": label}
                for problem in category.problems.values()
                if problem.group == group and problem.key not in likely
            ]
        options.append({"value": NOT_LISTED, "label": "My problem is not listed", "group": None})
        if likely and session.problem.extraction_method == "llm":
            reason = "A language model suggested the first one from your description. Check that it fits."
        elif len(likely) > 1:
            reason = "Your description could fit more than one problem."
        elif likely:
            reason = "FixIt picked the first one from your description."
        else:
            reason = "FixIt did not recognise the problem from your description."
        row = DiagnosticQuestion(
            question_key=SELECT_PROBLEM,
            position=max((q.position for q in session.questions), default=-1) + 1,
            text="Which of these is closest to your problem?",
            help_text=None,
            kind="single",
            options=options,
            reason=reason,
        )
        session.questions.append(row)
        return row

    def _finish(self, session: DiagnosticSession, *, stopped: bool = False) -> None:
        self._drop_open_question(session)
        session.status = "safety_stopped" if stopped else "completed"
        session.finished_at = datetime.now(UTC)
        self._store_faults(session)
        session.summary, session.summary_method = narration.summarise(
            self.problem(session), self.states(session), stopped=stopped, model=self.local_model, safety=self.safety
        )
        self.db.flush()

    def _rule_ids(self, session: DiagnosticSession) -> dict[tuple[str, str], uuid.UUID]:
        if not hasattr(self, "_cached_rule_ids"):
            self._cached_rule_ids = active_rule_ids(self.db, session.device.category)
        return self._cached_rule_ids

    def _store_faults(self, session: DiagnosticSession) -> None:
        session.faults.clear()
        self.db.flush()
        if session.status == "safety_stopped":
            return  # Half a diagnosis beside a safety warning could talk somebody out of the warning.
        rule_ids = self._rule_ids(session)
        question_ids = {question.question_key: question.id for question in session.questions}
        critical = self.critical_conditions(session)
        for position, state in enumerate(self.states(session)):
            guarded = self.safety.guard_steps(state.next_steps, critical)
            row = PossibleFault(
                fault_key=state.fault.key,
                name=state.fault.name,
                status=state.status,
                position=position,
                uncertainties=state.uncertainties,
                next_steps=guarded.steps if guarded.allowed else [],
            )
            row.evidence = [
                DiagnosticEvidence(
                    direction=item.direction,
                    strength=item.strength,
                    statement=item.statement,
                    question_id=question_ids.get(item.question_key or ""),
                    image_analysis_id=uuid.UUID(item.analysis_id) if item.analysis_id else None,
                    rule_id=rule_ids.get(
                        ("question", item.question_key) if item.question_key else ("damage", item.damage_class or "")
                    ),
                    position=index,
                )
                for index, item in enumerate(state.evidence)
            ]
            session.faults.append(row)
        self.db.flush()

    # Conversation

    def explain(self, user: User, session_id: uuid.UUID, message: str) -> ExplainOut:
        session = self.get(user, session_id, lock=True)
        current = next((question for question in session.questions if question.answer is None), None)
        if session.status != "in_progress" or current is None:
            raise Conflict("There is no open question to explain.")
        hits = self.safety.check_text(message, source="message")
        if hits:
            self._advance(session, hits)
            return ExplainOut(text=hits[0].condition.message, method="rules", safety_stopped=True)
        question = {
            "text": current.text,
            "help": current.help_text,
            "options": [option["label"] for option in current.options],
        }
        text, method = narration.explain_question(question, message, model=self.local_model, safety=self.safety)
        return ExplainOut(text=text, method=method)

    # Presentation

    def _question_out(self, row: DiagnosticQuestion) -> QuestionOut:
        values = row.answer.values if row.answer else []
        labels = [option["label"] for option in row.options if option["value"] in values]
        return QuestionOut(
            key=row.question_key,
            text=row.text,
            help=row.help_text,
            kind=row.kind,
            options=row.options,
            reason=row.reason,
            values=values,
            answer="; ".join(labels) or None,
            source=row.answer.source if row.answer else None,
            quote=row.answer.quote if row.answer else None,
        )

    def to_out(self, session: DiagnosticSession) -> SessionOut:
        category = self.category(session)
        problem = self.problem(session)
        answers = self.answers(session)
        current = next((question for question in session.questions if question.answer is None), None)
        remaining: int | None = 0
        if session.status == "in_progress":
            if session.problem.problem_key is None:
                remaining = None
            else:
                extra = current is not None and current.question_key in {self.safety.rules.screen.key, SELECT_PROBLEM}
                photos = images.evidence_from(session.images)
                upcoming = DiagnosticEngine(category).next_question(problem, answers, photos) if problem else None
                remaining = (upcoming.remaining if upcoming else 0) + extra
        return SessionOut(
            id=session.id,
            created_at=session.created_at,
            status=session.status,
            finished_at=session.finished_at,
            device=self._device_ref(session.device),
            problem=ProblemOut(
                description=session.problem.description,
                key=problem.key if problem else None,
                title=problem.title if problem else None,
                group=category.groups[problem.group] if problem else None,
                symptoms=session.problem.symptoms,
                extraction_method=session.problem.extraction_method,
                extraction_note=session.problem.extraction_note,
            ),
            answered=[self._question_out(question) for question in session.questions if question.answer],
            current_question=self._question_out(current) if current else None,
            questions_left_at_most=remaining,
            faults=self.faults_out(session),
            alerts=[AlertOut.model_validate(alert) for alert in self._alerts(session)],
            missing_information=DiagnosticEngine(category).missing_information(problem, answers) if problem else [],
            images=[images.to_out(image) for image in session.images],
            assistant_available=self.local_model is not None,
        )

    def _alerts(self, session: DiagnosticSession) -> list[SafetyAlert]:
        """The alerts of this session, plus every open one on the device, wherever it was raised."""
        on_device = devices.open_alerts(self.db, [session.device_id])
        return list({alert.id: alert for alert in [*session.alerts, *on_device]}.values())

    @staticmethod
    def _device_ref(device: Device) -> DeviceRef:
        return DeviceRef(id=device.id, name=devices.device_name(device), category=device.category)

    def faults_out(self, session: DiagnosticSession) -> list[FaultOut]:
        category, problem = self.category(session), self.problem(session)
        return [self._fault_out(row, category, explains=self._explains(problem, row)) for row in session.faults]

    @staticmethod
    def _explains(problem: ProblemDefinition | None, row: PossibleFault) -> bool:
        return problem is None or row.fault_key in problem.faults

    @staticmethod
    def _fault_out(row: PossibleFault, category: CategoryRules, *, explains: bool) -> FaultOut:
        fault = category.faults[row.fault_key]
        return FaultOut(
            key=row.fault_key,
            name=row.name,
            part=fault.part,
            status=row.status,
            explains_problem=explains,
            evidence=[
                EvidenceOut(
                    direction=item.direction,
                    strength=item.strength,
                    statement=item.statement,
                    source="photo" if item.image_analysis_id else "answer",
                )
                for item in row.evidence
            ],
            uncertainties=row.uncertainties,
            next_steps=row.next_steps,
            repair=fault.repair,
            cost=fault.cost,
        )

    def summary_out(self, session: DiagnosticSession) -> SessionSummary:
        problem = self.problem(session)
        return SessionSummary(
            id=session.id,
            created_at=session.created_at,
            status=session.status,
            finished_at=session.finished_at,
            device=self._device_ref(session.device),
            problem_title=problem.title if problem else None,
            description=session.problem.description,
        )

    def results(self, session: DiagnosticSession) -> ResultsOut:
        category = self.category(session)
        relevant = [
            row
            for row in session.faults
            if row.status in {"supported", "professional_inspection", "possible", "unknown"}
        ]
        stopped = session.status == "safety_stopped"
        return ResultsOut(
            session=self.to_out(session),
            final=session.status != "in_progress",
            summary=session.summary or narration.rule_summary(self.problem(session), self.states(session), stopped),
            summary_method=session.summary_method or "rules",
            steps=self._steps(session, relevant),
            technician_questions=self._technician_questions(category, relevant, stopped),
            uncertainties=self._uncertainties(session, relevant),
            disclaimer=DISCLAIMER,
        )

    def _steps(self, session: DiagnosticSession, relevant: list[PossibleFault]) -> list[StepOut]:
        if critical := self.critical_conditions(session):
            return [StepOut(text=text, fault=None, who="you") for text in self.safety.guard_steps([], critical).steps]
        if session.status == "safety_stopped":
            text = "The safety alert has been closed since. Start a new check to look for the cause."
            return [StepOut(text=text, fault=None, who="you")]
        category = self.category(session)
        steps: list[StepOut] = []
        problem = self.problem(session)
        causes = [row for row in relevant if self._explains(problem, row)]
        separate = [row for row in relevant if not self._explains(problem, row)]
        leading = [row for row in causes if row.status in {"supported", "professional_inspection"}] or causes[:3]
        for row in [*leading[:4], *separate]:
            fault = category.faults[row.fault_key]
            for text in row.next_steps:
                by_technician = text == fault.repair and fault.cost == "service"
                steps.append(StepOut(text=text, fault=row.name, who="technician" if by_technician else "you"))
        if not steps:
            steps.append(StepOut(text="Ask a repair professional to inspect the device.", fault=None, who="technician"))
        unique = {step.text: step for step in reversed(steps)}
        ordered = [step for step in steps if unique.pop(step.text, None)]
        return sorted(ordered, key=lambda step: step.who == "technician")

    def _technician_questions(self, category: CategoryRules, relevant: list[PossibleFault], stopped: bool) -> list[str]:
        general = [
            "What did you test, and what did you find?",
            "What is the full price with parts, labour and tax, and is the inspection fee deducted?",
            "What warranty do you give on the repair?",
        ]
        if stopped:
            return ["Is the device safe to use, charge and store?", "Which parts were affected?", *general]
        specific = [
            question
            for row in relevant
            if row.status != "unknown"
            for question in category.faults[row.fault_key].ask_technician
        ]
        return list(dict.fromkeys([*specific[:5], *general]))

    def _uncertainties(self, session: DiagnosticSession, relevant: list[PossibleFault]) -> list[str]:
        if session.status == "safety_stopped":
            return ["The cause is unknown, because FixIt stopped the check before it was complete."]
        category, problem = self.category(session), self.problem(session)
        causes = [row for row in relevant if self._explains(problem, row)]
        notes = [
            f"{row.name}: only an inspection inside the device can confirm it."
            for row in causes
            if category.faults[row.fault_key].confirm == "technician"
        ]
        if problem:
            keys = [row.fault_key for row in causes]
            topics = DiagnosticEngine(category).missing_information(problem, self.answers(session), keys)
            notes += [f"{topic[:1].upper()}{topic[1:]}." for topic in topics]
        else:
            notes.append("The cause is unknown, because FixIt has no rules for this problem.")
        if not session.images:
            notes.append("No photos were part of this check.")
        elif not any(image.analyses and image.analyses[-1].status == "completed" for image in session.images):
            notes.append("The photos were not analysed, so they are not part of the evidence.")
        return notes
