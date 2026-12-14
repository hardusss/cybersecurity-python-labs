import csv
import functools
import hashlib
import hmac
import inspect
import json
from collections.abc import Callable, Iterable
from datetime import datetime
from pathlib import Path

from shared.console import print_section, print_student, print_table
from shared.student import VARIANT_NUMBER

HASH_ALGORITHM = "sha224"
MIN_PASSWORD_LENGTH = 13
SALT = f"{VARIANT_NUMBER:05d}"

DATA_DIR = Path(__file__).resolve().parent / "data"
USERS_CSV = DATA_DIR / "users.csv"
LOG_JSON = DATA_DIR / "log.json"
CSV_FIELDS = ("login", "password_hash")
SENSITIVE_ARGS = frozenset({"password"})
MASK = "***"

users_to_register = (
    ("cloud_admin", "Cl0ud#Architect26"),
    ("devops_iryna", "Pipe1ine$Secure"),
    ("qa_maksym", "Qual1ty@Tester99"),
    ("partner_api", "Partn3r!Access24"),
    ("analyst_oleh", "Siem@Monitor2026"),
    ("sec_olena", "Vault#Secrets777"),
    ("dev_taras", "Build@Artifact01"),
    ("ops_sofiia", "Conta1ner&Reg2026"),
    ("auditor_ivan", "Audit^Trail2026"),
    ("intern_marta", "Learn1ng*Cyber26"),
)

users_db: list[dict[str, str]] = []


class ValidationError(Exception):
    """Пароль не відповідає вимогам варіанта."""


def generate_hash(password: str, salt: str = "00000") -> str:
    """Повернути хеш пароля з сіллю за алгоритмом варіанта."""
    if not password or not salt:
        raise ValueError("пароль і сіль не можуть бути порожніми")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValidationError(
            f"пароль коротший за {MIN_PASSWORD_LENGTH} символів"
        )
    return hashlib.new(HASH_ALGORITHM, (password + salt).encode()).hexdigest()


def create_user(username: str, password: str) -> tuple[str, str]:
    """Повернути пару логін і хеш пароля."""
    return username, generate_hash(password, SALT)


def create_users(
    users_list: Iterable[tuple[str, str]], path: Path = USERS_CSV
) -> int:
    """Записати користувачів у CSV і повернути їх кількість."""
    rows = [
        create_user(username, password) for username, password in users_list
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(CSV_FIELDS)
        writer.writerows(rows)
    return len(rows)


def read_users(path: Path = USERS_CSV) -> list[dict[str, str]]:
    """Прочитати користувачів із CSV-файлу."""
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def append_log(entry: dict, path: Path = LOG_JSON) -> None:
    """Додати подію в JSON-журнал."""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        events = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        events = []
    events.append(entry)
    path.write_text(
        json.dumps(events, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def log_event(func: Callable[..., bool]) -> Callable[..., bool]:
    """Записувати кожен виклик функції в журнал без пароля."""
    names = list(inspect.signature(func).parameters)

    @functools.wraps(func)
    def wrapper(*args: object, **kwargs: object) -> bool:
        succeeded = False
        try:
            succeeded = bool(func(*args, **kwargs))
            return succeeded
        finally:
            call = dict(zip(names, args, strict=False)) | kwargs
            append_log(
                {
                    "event": func.__name__,
                    "user": call.get("username", ""),
                    "result": "success" if succeeded else "failure",
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "args": [
                        MASK if name in SENSITIVE_ARGS else value
                        for name, value in zip(names, args, strict=False)
                    ],
                    "kwargs": {
                        key: MASK if key in SENSITIVE_ARGS else value
                        for key, value in kwargs.items()
                    },
                }
            )

    return wrapper


@log_event
def login(username: str, password: str) -> bool:
    """Перевірити логін і пароль за базою users_db."""
    if not username or not password:
        raise ValueError("логін і пароль не можуть бути порожніми")
    password_hash = generate_hash(password, SALT)
    stored = next(
        (row["password_hash"] for row in users_db if row["login"] == username),
        None,
    )
    return stored is not None and hmac.compare_digest(stored, password_hash)


def try_login(username: str, password: str) -> None:
    """Спробувати увійти і вивести результат або помилку."""
    label = f"login(user={username!r})"
    try:
        result = "success" if login(username, password) else "failure"
    except ValidationError as error:
        result = f"ValidationError: {error}"
    except ValueError as error:
        result = f"ValueError: {error}"
    print(f"{label:<32} -> {result}")


def main() -> None:
    """Зареєструвати користувачів, перевірити вхід і показати журнал."""
    print_section("Завдання 3. Хешування, CSV-база та JSON-журнал")
    print_student()
    print(
        f"Алгоритм: {HASH_ALGORITHM}, сіль: {SALT}, "
        f"мін. довжина пароля: {MIN_PASSWORD_LENGTH}"
    )

    try:
        count = create_users(users_to_register)
        print(f"\nЗареєстровано користувачів: {count} -> {USERS_CSV.name}")
        users_db[:] = read_users()

        print_table(
            ("Логін", f"Хеш пароля ({HASH_ALGORITHM})"),
            [(row["login"], row["password_hash"]) for row in users_db],
        )

        print("\nСпроби входу:")
        try_login("analyst_oleh", "Siem@Monitor2026")
        try_login("analyst_oleh", "Siem@Monitor2025")
        try_login("ghost_user", "Ghost@Password99")
        try_login("", "Siem@Monitor2026")
        try_login("devops_iryna", "short")

        print(f"\nОстанні записи {LOG_JSON.name}:")
        events = json.loads(LOG_JSON.read_text(encoding="utf-8"))
        print(json.dumps(events[-1], ensure_ascii=False, indent=2))
        print_table(
            ("Час", "Користувач", "Результат", "args"),
            [
                (
                    event["timestamp"],
                    event["user"] or "''",
                    event["result"],
                    event["args"],
                )
                for event in events[-5:]
            ],
        )
    except ValidationError as error:
        print(f"Помилка валідації: {error}")
    except FileNotFoundError as error:
        print(f"Файл не знайдено: {error.filename}")
    except PermissionError as error:
        print(f"Немає доступу до файлу: {error.filename}")
    except OSError as error:
        print(f"Помилка введення-виведення: {error}")
    except ValueError as error:
        print(f"Некоректні дані: {error}")


if __name__ == "__main__":
    main()
