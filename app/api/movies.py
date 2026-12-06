from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import OptionalViewer, Paging
from app.apps.catalog import services as catalog
from app.apps.catalog.schemas import MovieOption, MovieOut, MovieStats, MovieWithStats, RatingStats
from app.apps.catalog.services import MovieSort
from app.apps.journal import services as journal
from app.apps.journal.schemas import ArticleWithContext
from app.apps.social import services as social
from app.apps.social.schemas import FilmListWithContext, ReviewWithContext
from app.apps.social.services import ReviewSort

router = APIRouter(prefix="/movies", tags=["movies"])


@router.get("")
async def list_movies(
    page: Paging,
    genre: str | None = None,
    decade: Annotated[int | None, Query(multiple_of=10)] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    sort: MovieSort = MovieSort.popular,
) -> list[MovieWithStats]:
    """`getMovies(filters)` and `getPopularMovies(limit)` (sort=popular)."""
    return await catalog.list_movies(
        genre=genre, decade=decade, q=q, sort=sort, limit=page.limit, offset=page.offset
    )


@router.get("/genres")
async def list_genres() -> list[str]:
    """`getGenres`."""
    return await catalog.genres()


@router.get("/decades")
async def list_decades() -> list[int]:
    """`getDecades`, newest first."""
    return await catalog.decades()


@router.get("/options")
async def list_movie_options(page: Paging) -> list[MovieOption]:
    """Movie options for the list editor, in catalog order."""
    return await catalog.movie_options(page.limit, page.offset)


@router.get("/{slug}")
async def get_movie(slug: str) -> MovieOut:
    """`getMovie` from lib/movies.ts."""
    return await catalog.get_movie(slug)


@router.get("/{slug}/stats")
async def get_movie_stats(slug: str) -> MovieStats:
    """`getMovieStats`."""
    return await catalog.get_movie_stats(slug)


@router.get("/{slug}/ratings")
async def get_movie_ratings(slug: str) -> RatingStats:
    """`getRatingStats`."""
    return await catalog.get_movie_ratings(slug)


@router.get("/{slug}/reviews")
async def get_movie_reviews(
    slug: str, viewer: OptionalViewer, page: Paging, sort: ReviewSort = ReviewSort.popular
) -> list[ReviewWithContext]:
    """`getReviewsForMovie`."""
    return await social.reviews_for_movie(slug, sort, viewer, page.limit, page.offset)


@router.get("/{slug}/lists")
async def get_movie_lists(
    slug: str, viewer: OptionalViewer, page: Paging
) -> list[FilmListWithContext]:
    """`getListsForMovie`, most liked first."""
    return await social.lists_for_movie(slug, viewer, page.limit, page.offset)


@router.get("/{slug}/articles")
async def get_movie_articles(
    slug: str, viewer: OptionalViewer, page: Paging
) -> list[ArticleWithContext]:
    """`getArticlesForMovie`."""
    return await journal.articles_for_movie(slug, viewer, page.limit, page.offset)
