import hashlib
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Request, Response

from app.db import fetch, fetchrow
from app.schemas import CamelModel

router = APIRouter(prefix="/media", tags=["media"])
MAX_IMAGE_BYTES = 5 * 1024 * 1024


class UploadedImage(CamelModel):
    src: str


def image_type(contents: bytes) -> str:
    if contents.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if contents.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if contents[:4] == b"RIFF" and contents[8:12] == b"WEBP":
        return "image/webp"
    if contents.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    raise HTTPException(415, "تصویر باید با فرمت JPEG، PNG، WebP یا GIF باشد.")


async def upload_image(request: Request) -> UploadedImage:
    contents = bytearray()
    async for chunk in request.stream():
        if len(contents) + len(chunk) > MAX_IMAGE_BYTES:
            raise HTTPException(413, "حجم هر تصویر باید حداکثر ۵ مگابایت باشد.")
        contents.extend(chunk)

    data = bytes(contents)
    media_type = image_type(data)
    digest = hashlib.sha256(data).hexdigest()
    await fetch(
        "INSERT INTO image_assets (digest, media_type, contents) VALUES ({}, {}, {}) "
        "ON CONFLICT (digest) DO NOTHING",
        digest, media_type, data,
    )
    return UploadedImage(src=f"/media/{digest}")


@router.get("/{digest}")
async def get_image(digest: Annotated[str, Path(pattern=r"^[a-f0-9]{64}$")]) -> Response:
    row = await fetchrow("SELECT media_type, contents FROM image_assets WHERE digest = {}", digest)
    if row is None:
        raise HTTPException(404)
    return Response(
        row["contents"],
        media_type=row["media_type"],
        headers={
            "Cache-Control": "public, max-age=31536000, immutable",
            "X-Content-Type-Options": "nosniff",
        },
    )
