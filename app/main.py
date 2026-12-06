from contextlib import asynccontextmanager

from fastapi import FastAPI
from piccolo.engine import engine_finder

from app.api.router import api_router
from app.errors import install_error_handlers


@asynccontextmanager
async def lifespan(app: FastAPI):
    engine = engine_finder()
    await engine.start_connection_pool()
    yield
    await engine.close_connection_pool()


app = FastAPI(title="cinera-back", lifespan=lifespan)
install_error_handlers(app)
app.include_router(api_router)
