from typing import Annotated, Any

from fastapi import APIRouter, Path, Response, status

from labs.lab03 import repository
from labs.lab03.config import MAX_ID
from labs.lab03.schemas import CategoryCreate, CategoryRead, ErrorMessage

router = APIRouter(prefix="/categories", tags=["categories"])

CategoryId = Annotated[
    int, Path(gt=0, le=MAX_ID, description="Ідентифікатор категорії")
]


@router.get(
    "",
    response_model=list[CategoryRead],
    summary="Список категорій за зростанням id",
)
def list_categories() -> list[dict[str, Any]]:
    """Повернути всі категорії."""
    return repository.list_categories()


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=CategoryRead,
    summary="Створити категорію",
    responses={
        409: {"model": ErrorMessage, "description": "Назва вже зайнята"},
    },
)
def create_category(payload: CategoryCreate) -> dict[str, Any]:
    """Створити нову категорію."""
    return repository.create_category(payload.name)


@router.delete(
    "/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити порожню категорію",
    responses={
        404: {"model": ErrorMessage, "description": "Категорію не знайдено"},
        409: {"model": ErrorMessage, "description": "Категорія має записи"},
    },
)
def delete_category(category_id: CategoryId) -> Response:
    """Видалити категорію, якщо в ній немає записів."""
    repository.delete_category(category_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
