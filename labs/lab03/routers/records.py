from typing import Annotated, Any

from fastapi import APIRouter, Body, Path, Query, Response, status

from labs.lab03 import repository
from labs.lab03.config import (
    DEFAULT_LIMIT,
    MAX_BATCH_SIZE,
    MAX_ID,
    MAX_LIMIT,
    VALUE_MAX,
    VALUE_MIN,
)
from labs.lab03.schemas import (
    ErrorMessage,
    RecordCreate,
    RecordRead,
    RecordReplace,
    Status,
)

router = APIRouter(prefix="/records", tags=["records"])

RecordId = Annotated[
    int, Path(gt=0, le=MAX_ID, description="Ідентифікатор запису")
]
RecordBatch = Annotated[
    list[RecordCreate],
    Body(min_length=1, max_length=MAX_BATCH_SIZE),
]

NOT_FOUND = {
    404: {
        "model": ErrorMessage,
        "description": "Запис або категорію не знайдено",
    }
}
CONFLICT = {409: {"model": ErrorMessage, "description": "Дублікат code"}}


@router.get(
    "",
    response_model=list[RecordRead],
    summary="Список записів з фільтрами і поділом на сторінки",
)
def list_records(
    category_id: Annotated[
        int | None, Query(gt=0, le=MAX_ID, description="Лише записи категорії")
    ] = None,
    record_status: Annotated[
        Status | None, Query(alias="status", description="Стан перевірки")
    ] = None,
    min_value: Annotated[
        float | None,
        Query(ge=VALUE_MIN, le=VALUE_MAX, description="value >= min_value"),
    ] = None,
    q: Annotated[
        str | None,
        Query(min_length=1, max_length=120, description="Підрядок у title"),
    ] = None,
    limit: Annotated[
        int, Query(ge=1, le=MAX_LIMIT, description="Максимум записів")
    ] = DEFAULT_LIMIT,
    offset: Annotated[
        int, Query(ge=0, le=MAX_ID, description="Скільки записів пропустити")
    ] = 0,
) -> list[dict[str, Any]]:
    """Повернути записи з фільтрами і поділом на сторінки."""
    return repository.list_records(
        category_id, record_status, min_value, q, limit, offset
    )


@router.get(
    "/{record_id}",
    response_model=RecordRead,
    summary="Один запис",
    responses=NOT_FOUND,
)
def get_record(record_id: RecordId) -> dict[str, Any]:
    """Повернути один запис за id."""
    return repository.get_record(record_id)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=RecordRead,
    summary="Створити запис",
    responses=NOT_FOUND | CONFLICT,
)
def create_record(payload: RecordCreate) -> dict[str, Any]:
    """Створити один запис."""
    return repository.create_record(payload.model_dump())


@router.post(
    "/bulk",
    status_code=status.HTTP_201_CREATED,
    response_model=list[RecordRead],
    summary="Пакетне створення в одній транзакції",
    responses=NOT_FOUND | CONFLICT,
)
def create_records(payload: RecordBatch) -> list[dict[str, Any]]:
    """Створити пакет записів: усі або жодного."""
    return repository.create_records([item.model_dump() for item in payload])


@router.put(
    "/{record_id}",
    response_model=RecordRead,
    summary="Повна заміна змінюваних полів",
    responses=NOT_FOUND | CONFLICT,
)
def replace_record(
    record_id: RecordId, payload: RecordReplace
) -> dict[str, Any]:
    """Замінити всі змінювані поля запису."""
    return repository.replace_record(record_id, payload.model_dump())


@router.delete(
    "/{record_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити запис",
    responses=NOT_FOUND,
)
def delete_record(record_id: RecordId) -> Response:
    """Видалити запис за id."""
    repository.delete_record(record_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
