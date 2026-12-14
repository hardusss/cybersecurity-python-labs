import sqlite3
from collections.abc import Iterator, Mapping, Sequence
from contextlib import closing, contextmanager
from typing import Any

from labs.lab03.config import DEFAULT_LIMIT
from labs.lab03.database import get_connection

Row = dict[str, Any]

SELECT_RECORDS = """
    SELECT r.id, r.code, r.title, r.category_id, r.value, r.status,
           c.name AS category_name
    FROM records AS r
    JOIN categories AS c ON c.id = r.category_id
"""
INSERT_RECORD = """
    INSERT INTO records (code, title, category_id, value, status)
    VALUES (:code, :title, :category_id, :value, :status)
"""
UPDATE_RECORD = """
    UPDATE records
    SET code = :code, title = :title, category_id = :category_id,
        value = :value, status = :status
    WHERE id = :id
"""


class NotFoundError(LookupError):
    """Запис або категорію не знайдено."""


class ConflictError(Exception):
    """Зміна порушує унікальність або зв'язки даних."""


@contextmanager
def transaction() -> Iterator[sqlite3.Connection]:
    """Відкрити з'єднання і виконати блок в одній транзакції."""
    with closing(get_connection()) as connection:
        connection.row_factory = sqlite3.Row
        with connection:
            yield connection


def list_categories() -> list[Row]:
    """Повернути категорії за зростанням id."""
    with transaction() as db:
        rows = db.execute("SELECT id, name FROM categories ORDER BY id")
        return [dict(row) for row in rows]


def create_category(name: str) -> Row:
    """Створити категорію і повернути її."""
    try:
        with transaction() as db:
            cursor = db.execute(
                "INSERT INTO categories (name) VALUES (?)", (name,)
            )
    except sqlite3.IntegrityError as error:
        raise ConflictError(f"Категорія '{name}' вже існує") from error
    return {"id": cursor.lastrowid, "name": name}


def delete_category(category_id: int) -> None:
    """Видалити категорію, у якій немає записів."""
    try:
        with transaction() as db:
            deleted = db.execute(
                "DELETE FROM categories WHERE id = ?", (category_id,)
            ).rowcount
    except sqlite3.IntegrityError as error:
        raise ConflictError(
            f"Категорія {category_id} містить записи, видалення заборонено"
        ) from error
    if not deleted:
        raise NotFoundError(f"Категорію {category_id} не знайдено")


def _require_category(db: sqlite3.Connection, category_id: int) -> None:
    found = db.execute(
        "SELECT 1 FROM categories WHERE id = ?", (category_id,)
    ).fetchone()
    if found is None:
        raise NotFoundError(f"Категорію {category_id} не знайдено")


def _fetch_record(db: sqlite3.Connection, record_id: int) -> Row:
    row = db.execute(
        f"{SELECT_RECORDS} WHERE r.id = ?", (record_id,)
    ).fetchone()
    if row is None:
        raise NotFoundError(f"Запис {record_id} не знайдено")
    return dict(row)


def _write_record(
    db: sqlite3.Connection, sql: str, data: Mapping[str, Any]
) -> sqlite3.Cursor:
    """Перевірити категорію і виконати INSERT або UPDATE запису."""
    _require_category(db, data["category_id"])
    try:
        return db.execute(sql, data)
    except sqlite3.IntegrityError as error:
        raise ConflictError(
            f"Запис з code '{data['code']}' вже існує"
        ) from error


def get_record(record_id: int) -> Row:
    """Повернути запис разом з назвою категорії."""
    with transaction() as db:
        return _fetch_record(db, record_id)


def list_records(
    category_id: int | None = None,
    status: str | None = None,
    min_value: float | None = None,
    q: str | None = None,
    limit: int = DEFAULT_LIMIT,
    offset: int = 0,
) -> list[Row]:
    """Повернути записи з фільтрами, limit і offset."""
    filters = {
        "r.category_id = ?": category_id,
        "r.status = ?": status,
        "r.value >= ?": min_value,
        "instr(r.title, ?) > 0": q,
    }
    active = {
        sql: value for sql, value in filters.items() if value is not None
    }
    where = " AND ".join(active) or "1 = 1"
    with transaction() as db:
        rows = db.execute(
            f"{SELECT_RECORDS} WHERE {where} ORDER BY r.id LIMIT ? OFFSET ?",
            [*active.values(), limit, offset],
        )
        return [dict(row) for row in rows]


def create_record(data: Mapping[str, Any]) -> Row:
    """Створити запис і повернути його."""
    with transaction() as db:
        record_id = _write_record(db, INSERT_RECORD, data).lastrowid
        return _fetch_record(db, record_id)


def create_records(items: Sequence[Mapping[str, Any]]) -> list[Row]:
    """Створити пакет записів в одній транзакції."""
    with transaction() as db:
        ids = [
            _write_record(db, INSERT_RECORD, item).lastrowid for item in items
        ]
        return [_fetch_record(db, record_id) for record_id in ids]


def replace_record(record_id: int, data: Mapping[str, Any]) -> Row:
    """Замінити всі змінювані поля запису."""
    with transaction() as db:
        _fetch_record(db, record_id)
        _write_record(db, UPDATE_RECORD, {**data, "id": record_id})
        return _fetch_record(db, record_id)


def delete_record(record_id: int) -> None:
    """Видалити запис за id."""
    with transaction() as db:
        deleted = db.execute(
            "DELETE FROM records WHERE id = ?", (record_id,)
        ).rowcount
    if not deleted:
        raise NotFoundError(f"Запис {record_id} не знайдено")


def count_records() -> int:
    """Повернути кількість записів."""
    with transaction() as db:
        return db.execute("SELECT COUNT(*) FROM records").fetchone()[0]
