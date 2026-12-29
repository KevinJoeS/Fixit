import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, File, Form, UploadFile, status

from app.api.deps import AppSettings, CurrentUser, Db, Store
from app.diagnostic_rules.loader import get_categories
from app.schemas.device import (
    AlertOut,
    CategoryOut,
    DeviceIn,
    DeviceOut,
    ImageOut,
    ResolveAlertIn,
    UsageEventIn,
)
from app.services import devices, images

router = APIRouter(tags=["Devices"])


@router.get("/device-categories")
def list_categories() -> list[CategoryOut]:
    return [devices.category_out(category) for category in get_categories().values()]


@router.post("/devices", status_code=status.HTTP_201_CREATED)
def create_device(data: DeviceIn, user: CurrentUser, db: Db) -> DeviceOut:
    return devices.to_out(db, devices.create(db, user, data))


@router.get("/devices")
def list_devices(user: CurrentUser, db: Db) -> list[DeviceOut]:
    owned = devices.list_for(db, user)
    alerts = devices.open_alerts(db, [device.id for device in owned])
    return [devices.to_out(db, device, alerts) for device in owned]


@router.get("/devices/{device_id}")
def get_device(device_id: uuid.UUID, user: CurrentUser, db: Db) -> DeviceOut:
    return devices.to_out(db, devices.get(db, user, device_id))


@router.put("/devices/{device_id}")
def update_device(device_id: uuid.UUID, data: DeviceIn, user: CurrentUser, db: Db) -> DeviceOut:
    return devices.to_out(db, devices.update(db, user, device_id, data))


@router.delete("/devices/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_device(device_id: uuid.UUID, user: CurrentUser, db: Db, store: Store, background: BackgroundTasks) -> None:
    for key in devices.delete(db, user, device_id):
        background.add_task(store.delete, key)


@router.post("/devices/{device_id}/usage", status_code=status.HTTP_201_CREATED)
def add_usage_event(device_id: uuid.UUID, data: UsageEventIn, user: CurrentUser, db: Db) -> DeviceOut:
    """Records what happened to the device. Only these entries count as confirmed impact."""
    return devices.to_out(db, devices.add_usage_event(db, user, device_id, data))


@router.delete("/devices/{device_id}/usage/latest")
def undo_usage_event(device_id: uuid.UUID, user: CurrentUser, db: Db) -> DeviceOut:
    return devices.to_out(db, devices.remove_last_usage_event(db, user, device_id))


@router.post("/devices/{device_id}/images", status_code=status.HTTP_201_CREATED, tags=["Images"])
def upload_images(
    device_id: uuid.UUID,
    files: Annotated[list[UploadFile], File(description="JPG, PNG or WEBP photos")],
    views: Annotated[list[str], Form(description="What each photo shows, in the same order as the files")],
    user: CurrentUser,
    db: Db,
    store: Store,
    settings: AppSettings,
    session_id: Annotated[uuid.UUID | None, Form(description="Adds the photos to a check of this device")] = None,
) -> list[ImageOut]:
    # Reading one byte past the limit is enough to reject an oversized file without loading all of it.
    payload = [(file.filename or "photo", file.file.read(settings.max_image_bytes + 1)) for file in files]
    uploaded = images.upload(db, user, device_id, payload, views, store, settings, session_id)
    return [images.to_out(image) for image in uploaded]


@router.get("/devices/{device_id}/images", tags=["Images"])
def list_images(device_id: uuid.UUID, user: CurrentUser, db: Db) -> list[ImageOut]:
    return [images.to_out(image) for image in images.list_for(db, user, device_id)]


@router.post("/safety-alerts/{alert_id}/resolve", tags=["Safety"])
def resolve_alert(alert_id: uuid.UUID, data: ResolveAlertIn, user: CurrentUser, db: Db) -> AlertOut:
    return AlertOut.model_validate(devices.resolve_alert(db, user, alert_id, data))
