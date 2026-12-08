from fastapi import APIRouter

from app.schemas import ErrorOut

from . import admin, articles, auth, health, lists, media, movies, reviews, users

api_router = APIRouter(
    prefix="/api/v1",
    responses={
        401: {"model": ErrorOut, "description": "Missing or invalid bearer token"},
        404: {"model": ErrorOut, "description": "Not found"},
        422: {"model": ErrorOut, "description": "Invalid input"},
    },
)
for module in (health, auth, users, movies, reviews, lists, articles, admin, media):
    api_router.include_router(module.router)
