# Seed fixtures

Transcribed from the frontend mocks in `philmera-app` (read-only), field names unchanged:

| File | Source |
| --- | --- |
| `movies.json` | `lib/movies.ts` (curated) + `lib/tmdb-movies.ts`; TMDB films get the three standard `downloads` and `documentaries: []`, and keep `tmdbId` (`null` for curated films) |
| `users.json` | `lib/users.ts` (`favorites`, `watched`, `watchlist` and `following` become rows) |
| `reviews.json` | `lib/reviews.ts` (likes and dates kept) |
| `lists.json` | `lib/lists.ts` |
| `articles.json` | `lib/articles.ts` |

Ids like `"r1"` / `"l1"` are not kept: the database assigns integer ids.
