from datetime import datetime
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    username: str
    is_active: bool
    created_at: datetime


def validate_image_reference(value: str) -> str:
    if not value:
        return value
    if "\\" in value or any(character.isspace() for character in value):
        raise ValueError("Invalid image reference")
    url = urlsplit(value)
    if (value.startswith("/") and not value.startswith("//")) or (
        url.scheme == "https" and url.hostname and not url.username and not url.password
    ):
        return value
    raise ValueError("Use a site-relative path or an HTTPS URL")
