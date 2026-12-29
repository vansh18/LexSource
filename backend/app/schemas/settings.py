from pydantic import BaseModel, Field


class ModelSettingsResponse(BaseModel):
    base_url: str | None = None
    model: str | None = None
    api_key_configured: bool


class UpdateModelSettingsRequest(BaseModel):
    base_url: str = Field(min_length=8, max_length=500)
    model: str = Field(min_length=1, max_length=255)
