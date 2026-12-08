from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.apps.accounts import services as accounts
from app.errors import NOT_SIGNED_IN

bearer = HTTPBearer(auto_error=False, description="Session token from POST /auth/login")


async def current_user_optional(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> accounts.Viewer | None:
    """The signed-in user, or None. An invalid or expired token reads as anonymous."""
    if credentials is None:
        return None
    return await accounts.viewer_for_token(credentials.credentials)


async def current_user(
    viewer: Annotated[accounts.Viewer | None, Depends(current_user_optional)],
) -> accounts.Viewer:
    if viewer is None:
        raise HTTPException(401, NOT_SIGNED_IN, headers={"WWW-Authenticate": "Bearer"})
    return viewer


@dataclass
class Page:
    limit: int
    offset: int


def page(
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page:
    return Page(limit=limit, offset=offset)


OptionalViewer = Annotated[accounts.Viewer | None, Depends(current_user_optional)]
RequiredViewer = Annotated[accounts.Viewer, Depends(current_user)]
Paging = Annotated[Page, Depends(page)]


async def staff_user(viewer: RequiredViewer) -> accounts.Viewer:
    if not viewer.is_staff:
        raise HTTPException(403)
    return viewer


StaffViewer = Annotated[accounts.Viewer, Depends(staff_user)]
