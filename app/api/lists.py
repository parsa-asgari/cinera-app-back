from fastapi import APIRouter, Response

from app.api.deps import OptionalViewer, Paging, RequiredViewer
from app.apps.social import services as social
from app.apps.social.schemas import (
    CreateListInput,
    CreateListOut,
    FilmListWithContext,
    LikeOut,
    ListKey,
)
from app.apps.social.services import ListSort

router = APIRouter(prefix="/lists", tags=["lists"])


@router.get("")
async def list_lists(
    viewer: OptionalViewer, page: Paging, sort: ListSort = ListSort.popular
) -> list[FilmListWithContext]:
    """`getLists`. recent = last updated, newest = last created."""
    return await social.lists(sort, viewer, page.limit, page.offset)


@router.get("/keys")
async def list_keys(page: Paging) -> list[ListKey]:
    """`getAllListKeys` (static params), paginated."""
    return await social.list_keys(page.limit, page.offset)


@router.post("", status_code=201)
async def create_list(body: CreateListInput, viewer: RequiredViewer) -> CreateListOut:
    """`createList`. Returns the new slug (unique per user)."""
    return await social.create_list(viewer, body)


@router.delete("/{list_id}", status_code=204, response_class=Response)
async def delete_list(list_id: int, viewer: RequiredViewer) -> None:
    """`deleteList`: owner only."""
    await social.delete_list(viewer, list_id)


@router.put("/{list_id}/like")
async def like_list(list_id: int, viewer: RequiredViewer) -> LikeOut:
    """`toggleListLike(id, true)`. Idempotent."""
    return await social.like_list(viewer, list_id, True)


@router.delete("/{list_id}/like")
async def unlike_list(list_id: int, viewer: RequiredViewer) -> LikeOut:
    """`toggleListLike(id, false)`. Idempotent."""
    return await social.like_list(viewer, list_id, False)
