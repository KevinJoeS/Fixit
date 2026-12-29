import uuid

from fastapi import APIRouter, BackgroundTasks, status
from fastapi.responses import FileResponse

from app.api.deps import CurrentUser, Db, Diagnosis, Safety, Store, Vision
from app.core.errors import NotFound
from app.models import DeviceImage
from app.schemas.device import ImageOut, ReviewFindingIn
from app.services import images

router = APIRouter(prefix="/images", tags=["Images"])


def _refresh_session(image: DeviceImage, user: CurrentUser, diagnosis: Diagnosis) -> None:
    if image.session_id:
        diagnosis.refresh(diagnosis.get(user, image.session_id, lock=True))


@router.post("/{image_id}/analyze")
def analyze_image(
    image_id: uuid.UUID, user: CurrentUser, db: Db, store: Store, vision: Vision, safety: Safety, diagnosis: Diagnosis
) -> ImageOut:
    """Analyses one photo. The status says 'unavailable' when no vision model is set up."""
    analysis = images.analyse(db, user, image_id, store, vision, safety)
    _refresh_session(analysis.image, user, diagnosis)
    return images.to_out(analysis.image)


@router.post("/{image_id}/review")
def review_finding(
    image_id: uuid.UUID, data: ReviewFindingIn, user: CurrentUser, db: Db, safety: Safety, diagnosis: Diagnosis
) -> ImageOut:
    """Confirms or rejects one finding. Confirmed findings weigh more, and rejected ones no longer count."""
    image = images.review_finding(db, user, image_id, data.finding_id, data.review, safety)
    _refresh_session(image, user, diagnosis)
    return images.to_out(image)


@router.get("/{image_id}/file", response_class=FileResponse)
def image_file(image_id: uuid.UUID, user: CurrentUser, db: Db, store: Store) -> FileResponse:
    image = images.get(db, user, image_id)
    path = store.path(image.storage_key)
    if not path.is_file():
        raise NotFound("The photo file is missing from storage.")
    return FileResponse(path, media_type=image.content_type, headers={"Cache-Control": "private, max-age=3600"})


@router.delete("/{image_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_image(
    image_id: uuid.UUID, user: CurrentUser, db: Db, store: Store, diagnosis: Diagnosis, background: BackgroundTasks
) -> None:
    session_id = images.get(db, user, image_id).session_id
    background.add_task(store.delete, images.delete(db, user, image_id))
    if session_id:
        diagnosis.refresh(diagnosis.get(user, session_id, lock=True))
