import asyncio
import sys

from app.seed.loader import main

sys.exit(asyncio.run(main()))
