"""Every error leaves the API as ``{"error": "<Farsi message>"}``."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

DEFAULT_MESSAGES = {
    400: "درخواست نامعتبر است.",
    401: "ابتدا وارد شوید.",
    403: "اجازه‌ی این کار را ندارید.",
    404: "پیدا نشد.",
    405: "این روش درخواست پشتیبانی نمی‌شود.",
    409: "این مورد از قبل وجود دارد.",
    422: "اطلاعات ارسالی نامعتبر است.",
}
FALLBACK = "خطایی رخ داد. دوباره تلاش کنید."

NOT_SIGNED_IN = "ابتدا وارد شوید."
USER_NOT_FOUND = "کاربر پیدا نشد."
MOVIE_NOT_FOUND = "فیلم پیدا نشد."
REVIEW_NOT_FOUND = "نقد پیدا نشد."
LIST_NOT_FOUND = "لیست پیدا نشد."
ARTICLE_NOT_FOUND = "مقاله پیدا نشد."


def _is_farsi(text: str) -> bool:
    return any("؀" <= ch <= "ۿ" for ch in text)


def _message(status_code: int, detail: object) -> str:
    # Our own HTTPExceptions carry a Farsi string; framework ones ("Not Found") don't.
    if isinstance(detail, str) and _is_farsi(detail):
        return detail
    return DEFAULT_MESSAGES.get(status_code, FALLBACK)


async def http_exception_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    return JSONResponse(
        {"error": _message(exc.status_code, exc.detail)},
        status_code=exc.status_code,
        headers=getattr(exc, "headers", None),
    )


async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse({"error": DEFAULT_MESSAGES[422]}, status_code=422)


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
