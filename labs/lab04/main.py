import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import requests

from labs.lab04 import analysis, api_client
from shared.student import VARIANT_NUMBER

CVE_PATTERN = re.compile(r"CVE-[0-9]{4}-[0-9]{4,}")
VARIANT_RANGE = range(1, 16)


def cve_argument(value: str) -> str:
    """Перевірити формат ідентифікатора CVE для argparse."""
    if not CVE_PATTERN.fullmatch(value):
        raise argparse.ArgumentTypeError(
            f"очікується ідентифікатор виду CVE-2021-44228, отримано {value!r}"
        )
    return value


def build_parser() -> argparse.ArgumentParser:
    """Описати аргументи командного рядка."""
    parser = argparse.ArgumentParser(
        prog="python -m labs.lab04.main",
        description="Перегляд запису NVD і правило варіанта для CVSS v3.1",
    )
    parser.add_argument(
        "--cve", required=True, type=cve_argument, help="ідентифікатор CVE"
    )
    parser.add_argument(
        "--input",
        type=Path,
        help="локальна відповідь NVD у JSON; без неї виконується запит",
    )
    return parser


def load_response(path: Path) -> Any:
    """Прочитати UTF-8 JSON-файл з відповіддю NVD."""
    return json.loads(path.read_text(encoding="utf-8"))


def variant_is_valid(value: object) -> bool:
    """Перевірити, що варіант - ціле число 1-15, а не bool."""
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and value in VARIANT_RANGE
    )


def fail(message: str) -> int:
    """Вивести повідомлення про помилку у stderr і повернути код 1."""
    print(f"Помилка: {message}", file=sys.stderr)
    return 1


def obtain(args: argparse.Namespace) -> Any:
    """Отримати відповідь із файла або з NVD."""
    if args.input is not None:
        return load_response(args.input)
    return api_client.fetch_response(args.cve)


def main(argv: list[str] | None = None) -> int:
    """Розібрати аргументи, отримати дані, вивести JSON-звіт."""
    args = build_parser().parse_args(argv)
    if not variant_is_valid(VARIANT_NUMBER):
        print(
            f"Помилка: VARIANT_NUMBER має бути цілим числом від 1 до 15, "
            f"отримано {VARIANT_NUMBER!r}",
            file=sys.stderr,
        )
        return 2
    source = f"файл {args.input}" if args.input else "відповідь NVD"
    try:
        payload = obtain(args)
        record = analysis.extract_record(payload, args.cve)
        report = analysis.build_report(record, args.cve, VARIANT_NUMBER)
    except requests.exceptions.Timeout:
        return fail("NVD не відповів у межах таймауту (3.05 с, 10 с)")
    except requests.exceptions.ConnectionError:
        return fail("не вдалося з'єднатися з NVD")
    except requests.exceptions.HTTPError as error:
        status = getattr(error.response, "status_code", "невідомо")
        return fail(f"NVD повернув HTTP-помилку зі статусом {status}")
    except api_client.UnexpectedStatusError as error:
        return fail(f"NVD повернув статус {error.status_code} замість 200")
    except requests.exceptions.RequestException as error:
        return fail(f"запит до NVD не виконано ({type(error).__name__})")
    except FileNotFoundError:
        return fail(f"файл {args.input} не знайдено")
    except IsADirectoryError:
        return fail(f"{args.input} є каталогом, а не файлом")
    except PermissionError:
        return fail(f"немає доступу до файла {args.input}")
    except UnicodeDecodeError:
        return fail(f"{source} не є текстом UTF-8")
    except json.JSONDecodeError:
        return fail(f"{source} не є коректним JSON")
    except OSError as error:
        return fail(f"не вдалося прочитати {args.input}: {error.strerror}")
    except ValueError as error:
        return fail(f"{source} не відповідає очікуваній структурі: {error}")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
