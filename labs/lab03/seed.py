import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from labs.lab03 import repository
from labs.lab03.config import MAX_ID
from labs.lab03.database import (
    DATABASE_PATH,
    get_connection,
    initialize_database,
)
from labs.lab03.schemas import CategoryCreate, RecordCreate
from shared.console import print_table

SEED_PATH = Path(__file__).resolve().parent / "data" / "seed.json"


class CategorySeed(CategoryCreate):
    """Категорія з seed.json разом з id."""

    id: int = Field(gt=0, le=MAX_ID, strict=True)


class SeedData(BaseModel):
    """Вміст файлу seed.json."""

    model_config = ConfigDict(extra="forbid")

    categories: list[CategorySeed] = Field(min_length=1)
    records: list[RecordCreate] = Field(min_length=1)


def load_seed(path: Path = SEED_PATH) -> SeedData:
    """Прочитати і перевірити seed.json."""
    return SeedData.model_validate_json(path.read_text(encoding="utf-8"))


def seed_database(data: SeedData) -> bool:
    """Заповнити порожню базу або повернути False, якщо дані є."""
    initialize_database()
    with closing(get_connection()) as connection, connection:
        has_data = connection.execute(
            "SELECT EXISTS (SELECT 1 FROM categories) "
            "OR EXISTS (SELECT 1 FROM records)"
        ).fetchone()[0]
        if has_data:
            return False
        connection.executemany(
            "INSERT INTO categories (id, name) VALUES (:id, :name)",
            [category.model_dump() for category in data.categories],
        )
        connection.executemany(
            repository.INSERT_RECORD,
            [record.model_dump() for record in data.records],
        )
    return True


def main() -> int:
    """Заповнити базу і вивести її вміст."""
    try:
        data = load_seed()
    except FileNotFoundError:
        print(f"Файл {SEED_PATH.name} не знайдено")
        return 1
    except ValidationError as error:
        print(f"{SEED_PATH.name} містить некоректні дані, базу не змінено:")
        print(error)
        return 1

    try:
        created = seed_database(data)
    except sqlite3.IntegrityError as error:
        print(f"Початкові дані порушують обмеження бази ({error}).")
        print("Транзакцію скасовано, жоден запис не збережено.")
        return 1

    if created:
        print(
            f"Базу {DATABASE_PATH.name} заповнено: "
            f"{len(data.categories)} категорії, {len(data.records)} записів."
        )
    else:
        print(
            f"База {DATABASE_PATH.name} вже містить дані. "
            "Повторне заповнення пропущено, змін не внесено."
        )

    records = repository.list_records(limit=100)
    print(f"Записів у базі: {repository.count_records()}\n")
    print_table(
        ("id", "code", "title", "category", "value, хв", "status"),
        [
            (
                row["id"],
                row["code"],
                row["title"],
                row["category_name"],
                row["value"],
                row["status"],
            )
            for row in records
        ],
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
