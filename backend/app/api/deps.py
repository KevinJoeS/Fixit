"""Dependencies shared by the routes."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.ai.llm import LanguageModel, get_language_model
from app.core.config import Settings, get_settings
from app.database.session import get_db
from app.models import User
from app.services import profile
from app.services.repairability.service import AssessmentService
from app.services.safety.engine import SafetyEngine, get_safety_engine
from app.services.storage import FileStore
from app.services.troubleshooting.service import DiagnosisService
from app.services.vision.base import VisionProvider
from app.services.vision.registry import get_vision_provider

# scope="function" commits before the response is sent, so a client never sees
# a success that has not been saved yet.
Db = Annotated[Session, Depends(get_db, scope="function")]
AppSettings = Annotated[Settings, Depends(get_settings)]
Safety = Annotated[SafetyEngine, Depends(get_safety_engine)]
Model = Annotated[LanguageModel | None, Depends(get_language_model)]
Vision = Annotated[VisionProvider | None, Depends(get_vision_provider)]


def get_current_user(db: Db) -> User:
    return profile.current(db)


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_store(settings: AppSettings) -> FileStore:
    return FileStore(settings.storage_dir)


Store = Annotated[FileStore, Depends(get_store)]


def get_diagnosis(db: Db, safety: Safety, model: Model) -> DiagnosisService:
    return DiagnosisService(db, safety, model)


Diagnosis = Annotated[DiagnosisService, Depends(get_diagnosis)]


def get_assessments(db: Db, diagnosis: Diagnosis) -> AssessmentService:
    return AssessmentService(db, diagnosis)


Assessments = Annotated[AssessmentService, Depends(get_assessments)]
