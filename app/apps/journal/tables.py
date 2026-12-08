from piccolo.columns import JSONB, Boolean, Date, ForeignKey, Integer, Text, Varchar
from piccolo.columns.base import OnDelete
from piccolo.constraints import Check, Unique
from piccolo.table import Table

from app.apps.catalog.tables import Movie
from app.apps.core.tables import User

ARTICLE_CATEGORIES = ("feature", "essay", "behind-the-scenes", "craft")


class Article(Table, tablename="articles"):
    slug = Varchar(length=150, unique=True)
    title = Varchar(length=255)
    excerpt = Text(default="")
    category = Varchar(length=32, index=True)
    author = ForeignKey(User, null=False, on_delete=OnDelete.cascade, index=True)
    cover = Varchar(length=255)
    published_at = Date(index=True)
    body = JSONB(default=[])
    featured = Boolean(default=False)
    like_count = Integer(default=0)
    edit_version = Integer(default=0)

    articles_category = Check("category IN ('feature', 'essay', 'behind-the-scenes', 'craft')")
    articles_like_count_nonnegative = Check("like_count >= 0")


class ArticleMovie(Table, tablename="article_movies"):
    article = ForeignKey(Article, null=False, on_delete=OnDelete.cascade)
    movie = ForeignKey(Movie, null=False, on_delete=OnDelete.cascade, index=True)
    position = Integer()

    article_movies_unique = Unique(["article", "movie"])


class ArticleLike(Table, tablename="article_likes"):
    user = ForeignKey(User, null=False, on_delete=OnDelete.cascade)
    article = ForeignKey(Article, null=False, on_delete=OnDelete.cascade, index=True)

    article_likes_unique = Unique(["user", "article"])
