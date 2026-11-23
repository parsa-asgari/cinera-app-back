from fastapi import APIRouter

from app.apps.core.tables import User

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict[str, str]:
    await User.raw("SELECT 1")
    return {"status": "ok"}
