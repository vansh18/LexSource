from fastapi import APIRouter, Depends, HTTPException

from app.models.user import User
from app.schemas.settings import ModelSettingsResponse, UpdateModelSettingsRequest
from app.services.auth import get_current_user, require_admin
from app.services.model_settings import get_model_settings, save_model_settings


router = APIRouter(prefix="/api/v1/settings", tags=["Settings"])


@router.get("/model", response_model=ModelSettingsResponse)
def read_model_settings(_user: User = Depends(get_current_user)):
    return get_model_settings()


@router.put("/model", response_model=ModelSettingsResponse)
def update_model_settings(request: UpdateModelSettingsRequest, _admin: User = Depends(require_admin)):
    try:
        return save_model_settings(request.base_url, request.model)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
