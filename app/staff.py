"""Grant or revoke Cinera staff privileges for an existing account."""

import argparse
import asyncio

from app.db import fetchrow


async def set_staff(username: str, enabled: bool) -> None:
    row = await fetchrow(
        "UPDATE users SET is_staff = {} WHERE username = {} RETURNING username",
        enabled,
        username,
    )
    if row is None:
        raise SystemExit(f"User not found: {username}")
    print(f"Staff access {'granted' if enabled else 'revoked'} for {row['username']}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("grant", "revoke"))
    parser.add_argument("username")
    args = parser.parse_args()
    asyncio.run(set_staff(args.username, args.action == "grant"))
