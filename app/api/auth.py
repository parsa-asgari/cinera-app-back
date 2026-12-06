from fastapi import APIRouter, Response

from app.api.deps import RequiredViewer
from app.apps.accounts import services
from app.apps.accounts.schemas import LoginIn, LoginOut, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
async def login(body: LoginIn) -> LoginOut:
    """Replaces the mocked `app/api/auth/login` route. Email is matched case-insensitively."""
    return await services.login(body.email, body.password)


@router.post("/logout", status_code=204, response_class=Response)
async def logout(viewer: RequiredViewer) -> None:
    """Deletes the session behind the bearer token."""
    await services.logout(viewer)


@router.get("/me")
async def me(viewer: RequiredViewer) -> UserOut:
    """`getCurrentUser`: the signed-in user, or 401."""
    return (await services.load_users([viewer.id]))[viewer.id]
