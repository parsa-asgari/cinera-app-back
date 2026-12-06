from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import OptionalViewer, Paging, RequiredViewer
from app.apps.accounts import services as accounts
from app.apps.accounts.schemas import FollowOut, UserProfileOut, UserStats
from app.apps.catalog.schemas import RatingStats
from app.apps.journal import services as journal
from app.apps.journal.schemas import ArticleWithContext
from app.apps.social import services as social
from app.apps.social.schemas import (
    FilmListWithContext,
    ReviewWithContext,
    UserCard,
    UserFilmOut,
)
from app.apps.social.services import ListSort, ReviewSort, Shelf

router = APIRouter(prefix="/users", tags=["users"])


@router.get("")
async def list_users(viewer: OptionalViewer, page: Paging) -> list[UserCard]:
    """`getUsers` as the /users page uses it: cards with stats and favorites, most followed first."""
    return await social.user_cards(viewer, page.limit, page.offset)


@router.get("/{username}")
async def get_user(username: str, viewer: OptionalViewer) -> UserProfileOut:
    """`getUser`."""
    return await accounts.get_profile(username, viewer)


@router.get("/{username}/stats")
async def get_user_stats(username: str) -> UserStats:
    """`getUserStats`."""
    return await accounts.get_user_stats(username)


@router.get("/{username}/followers")
async def get_followers(
    username: str, viewer: OptionalViewer, page: Paging
) -> list[UserProfileOut]:
    """`getFollowers`."""
    return await accounts.followers(username, viewer, page.limit, page.offset)


@router.get("/{username}/following")
async def get_following(
    username: str, viewer: OptionalViewer, page: Paging
) -> list[UserProfileOut]:
    """`getFollowing`."""
    return await accounts.following(username, viewer, page.limit, page.offset)


@router.put("/{username}/follow")
async def follow(username: str, viewer: RequiredViewer) -> FollowOut:
    """`toggleFollow(username, true)`. Idempotent; following yourself is a 422."""
    return await accounts.follow(viewer, username)


@router.delete("/{username}/follow")
async def unfollow(username: str, viewer: RequiredViewer) -> FollowOut:
    """`toggleFollow(username, false)`. Idempotent."""
    return await accounts.unfollow(viewer, username)


@router.get("/{username}/films")
async def get_user_films(
    username: str,
    shelf: Annotated[Shelf, Query()],
    viewer: OptionalViewer,
    page: Paging,
) -> list[UserFilmOut]:
    """`getUserFilms(username, shelf)`: each film with the user's own review, if any."""
    return await social.user_films(username, shelf, viewer, page.limit, page.offset)


@router.get("/{username}/ratings")
async def get_user_ratings(username: str) -> RatingStats:
    """`getUserRatingStats`."""
    return await social.user_rating_stats(username)


@router.get("/{username}/reviews")
async def get_user_reviews(
    username: str, viewer: OptionalViewer, page: Paging, sort: ReviewSort = ReviewSort.recent
) -> list[ReviewWithContext]:
    """`getReviewsByUser`."""
    return await social.reviews_by_user(username, sort, viewer, page.limit, page.offset)


@router.get("/{username}/reviews/{movie_slug}")
async def get_user_review(
    username: str, movie_slug: str, viewer: OptionalViewer
) -> ReviewWithContext:
    """`getReview(username, movieSlug)`."""
    return await social.get_review(username, movie_slug, viewer)


@router.get("/{username}/lists")
async def get_user_lists(
    username: str, viewer: OptionalViewer, page: Paging, sort: ListSort = ListSort.recent
) -> list[FilmListWithContext]:
    """`getListsByUser`."""
    return await social.lists_by_user(username, sort, viewer, page.limit, page.offset)


@router.get("/{username}/lists/{slug}")
async def get_user_list(username: str, slug: str, viewer: OptionalViewer) -> FilmListWithContext:
    """`getList(username, slug)`."""
    return await social.get_list(username, slug, viewer)


@router.get("/{username}/articles")
async def get_user_articles(
    username: str, viewer: OptionalViewer, page: Paging
) -> list[ArticleWithContext]:
    """`getArticlesByAuthor`."""
    return await journal.articles_by_author(username, viewer, page.limit, page.offset)
