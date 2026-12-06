from fastapi import APIRouter, Response

from app.api.deps import OptionalViewer, Paging, RequiredViewer
from app.apps.social import services as social
from app.apps.social.schemas import LikeOut, LogFilmInput, ReviewKey, ReviewWithContext

router = APIRouter(tags=["reviews"])


@router.get("/reviews/popular")
async def popular_reviews(viewer: OptionalViewer, page: Paging) -> list[ReviewWithContext]:
    """`getPopularReviews(limit)`: most liked first."""
    return await social.popular_reviews(viewer, page.limit, page.offset)


@router.get("/reviews/keys")
async def review_keys(page: Paging) -> list[ReviewKey]:
    """`getAllReviewKeys` (static params), paginated."""
    return await social.review_keys(page.limit, page.offset)


@router.put("/reviews/{review_id}/like")
async def like_review(review_id: int, viewer: RequiredViewer) -> LikeOut:
    """`toggleReviewLike(id, true)`. Idempotent."""
    return await social.like_review(viewer, review_id, True)


@router.delete("/reviews/{review_id}/like")
async def unlike_review(review_id: int, viewer: RequiredViewer) -> LikeOut:
    """`toggleReviewLike(id, false)`. Idempotent."""
    return await social.like_review(viewer, review_id, False)


@router.put("/me/reviews/{movie_slug}")
async def log_film(
    movie_slug: str, body: LogFilmInput, viewer: RequiredViewer
) -> ReviewWithContext:
    """`logFilm`: upserts the viewer's review, marks the film watched, drops it from the
    watchlist."""
    return await social.log_film(viewer, movie_slug, body)


@router.delete("/me/reviews/{movie_slug}", status_code=204, response_class=Response)
async def delete_review(movie_slug: str, viewer: RequiredViewer) -> None:
    """`deleteReview`: deletes the viewer's own review of this film."""
    await social.delete_review(viewer, movie_slug)
