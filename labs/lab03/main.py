import logging
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from labs.lab03.config import APP_DESCRIPTION, APP_TITLE, APP_VERSION
from labs.lab03.database import initialize_database
from labs.lab03.repository import ConflictError, NotFoundError
from labs.lab03.routers import categories, records
from labs.lab03.schemas import StudentRead
from shared.student import GROUP_NAME, STUDENT_NAME, VARIANT_NUMBER

logger = logging.getLogger("lab03")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Створити таблиці під час запуску застосунку."""
    initialize_database()
    yield


app = FastAPI(
    title=APP_TITLE,
    description=APP_DESCRIPTION,
    version=APP_VERSION,
    lifespan=lifespan,
)
app.include_router(categories.router)
app.include_router(records.router)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(
    _: Request, error: RequestValidationError
) -> JSONResponse:
    """Повернути 422 без вхідних значень клієнта."""
    details = [
        {"type": item["type"], "loc": list(item["loc"]), "msg": item["msg"]}
        for item in error.errors()
    ]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={"detail": details},
    )


@app.exception_handler(NotFoundError)
async def handle_not_found(_: Request, error: NotFoundError) -> JSONResponse:
    """Перетворити NotFoundError на відповідь 404."""
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND, content={"detail": str(error)}
    )


@app.exception_handler(ConflictError)
async def handle_conflict(_: Request, error: ConflictError) -> JSONResponse:
    """Перетворити ConflictError на відповідь 409."""
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT, content={"detail": str(error)}
    )


@app.exception_handler(sqlite3.Error)
async def handle_database_error(
    request: Request, error: sqlite3.Error
) -> JSONResponse:
    """Записати помилку бази в лог і повернути 500."""
    logger.error(
        "Database error on %s %s: %r", request.method, request.url.path, error
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Помилка роботи з базою даних"},
    )


@app.get("/ping", tags=["service"], summary="Перевірка доступності API")
def ping() -> dict[str, str]:
    """Перевірити доступність API."""
    return {"status": "ok"}


@app.get("/student", tags=["service"], summary="Дані студента")
def student() -> StudentRead:
    """Повернути ПІБ, групу і варіант студента."""
    return StudentRead(
        student_name=STUDENT_NAME,
        group_name=GROUP_NAME,
        variant_number=VARIANT_NUMBER,
    )
