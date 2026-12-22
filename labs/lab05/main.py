import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from labs.lab05 import analysis
from labs.lab05.parsing import RAW_COLUMNS, PageStructureError, parse_page
from labs.lab05.settings import VARIANTS, VariantSettings
from shared.console import print_section, print_student, print_table
from shared.student import VARIANT_NUMBER

PAGE_FILES = ("page_1.html", "page_2.html")
OUTPUT_FILES = (
    "clean.csv",
    "rejected.csv",
    "group_summary.csv",
    "summary.json",
)
DATE_FORMAT = "%Y-%m-%d"


class RunError(Exception):
    """Помилка запуску з поясненням для користувача."""


@dataclass(frozen=True)
class Outcome:
    """Усе, що потрібно записати і показати після аналізу."""

    settings: VariantSettings
    cleaning: analysis.CleaningResult
    groups: pd.DataFrame
    summary: dict[str, Any]


def build_parser() -> argparse.ArgumentParser:
    """Описати аргументи --input-dir і --output-dir."""
    parser = argparse.ArgumentParser(
        prog="python -m labs.lab05.main",
        description="Парсинг двох HTML-сторінок і аналіз спостережень",
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        required=True,
        help="каталог з page_1.html і page_2.html",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="новий або порожній каталог для результатів",
    )
    return parser


def read_page(path: Path) -> str:
    """Прочитати HTML-файл як UTF-8 з поясненням помилок."""
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise RunError(f"файл {path} не знайдено") from None
    except UnicodeDecodeError:
        raise RunError(f"файл {path} не є текстом UTF-8") from None
    except OSError as error:
        raise RunError(
            f"не вдалося прочитати {path}: {error.strerror}"
        ) from None


def load_raw(input_dir: Path) -> pd.DataFrame:
    """Розібрати обидві сторінки і зібрати первинну таблицю."""
    records: list[dict[str, object]] = []
    for name in PAGE_FILES:
        html = read_page(input_dir / name)
        try:
            records.extend(parse_page(html, name))
        except PageStructureError as error:
            raise RunError(
                f"неправильна структура сторінки: {error}"
            ) from None
    return pd.DataFrame(records, columns=list(RAW_COLUMNS))


def analyze(raw: pd.DataFrame, variant: int) -> Outcome:
    """Очистити дані, побудувати зведення і summary.json."""
    settings = VARIANTS[variant]
    cleaning = analysis.clean_data(raw)
    if cleaning.clean.empty:
        raise RunError("після очищення не залишилося придатних рядків")
    try:
        quality = cleaning.quality(len(raw))
        summary = analysis.build_summary(
            variant,
            settings.threshold,
            quality,
            analysis.numpy_summary(cleaning.clean),
            analysis.correlations(cleaning.clean),
        )
        json.dumps(summary, allow_nan=False)
    except (analysis.CalculationError, ValueError) as error:
        raise RunError(f"помилка обчислення: {error}") from None
    groups = analysis.group_summary(cleaning.clean, settings.threshold)
    return Outcome(settings, cleaning, groups, summary)


def check_output_dir(path: Path) -> None:
    """Дозволити лише новий або порожній каталог результатів."""
    if path.exists() and not path.is_dir():
        raise RunError(f"{path} існує і не є каталогом")
    if path.is_dir() and any(path.iterdir()):
        raise RunError(f"каталог {path} не порожній, перезапис заборонено")


def write_outputs(outcome: Outcome, path: Path) -> None:
    """Записати чотири вихідні файли в UTF-8."""
    try:
        path.mkdir(parents=True, exist_ok=True)
        outcome.cleaning.clean.to_csv(
            path / "clean.csv",
            index=False,
            encoding="utf-8",
            date_format=DATE_FORMAT,
        )
        outcome.cleaning.rejected.to_csv(
            path / "rejected.csv", index=False, encoding="utf-8"
        )
        outcome.groups.to_csv(
            path / "group_summary.csv", index=False, encoding="utf-8"
        )
        (path / "summary.json").write_text(
            json.dumps(
                outcome.summary, ensure_ascii=False, indent=2, allow_nan=False
            )
            + "\n",
            encoding="utf-8",
        )
    except OSError as error:
        raise RunError(
            f"не вдалося записати результати в {path} ({error.strerror}), "
            "результат неповний"
        ) from None


def rounded(value: float | None) -> str:
    """Показати число з чотирма знаками або null."""
    return "null" if value is None else f"{value:.4f}"


def show(outcome: Outcome, output_dir: Path) -> None:
    """Вивести підсумок запуску після запису всіх файлів."""
    settings, summary = outcome.settings, outcome.summary
    print_student()
    print(f"Варіант {summary['variant']}: {settings.domain}, {settings.unit}")
    print(f"x - {settings.x_label}; y - {settings.y_label}")
    print(f"Відбір: y >= {settings.threshold}")
    print_section("Якість даних")
    print_table(["Показник", "Значення"], summary["quality"].items())
    print_section(f"Зведення по групах (y >= {settings.threshold})")
    print_table(
        list(outcome.groups.columns),
        outcome.groups.round(3).fillna("").itertuples(index=False),
    )
    numbers = summary["numpy_summary"]
    print_section("NumPy, усі відомі y")
    print(
        f"mean_y = {rounded(numbers['mean_y'])}, "
        f"std_y (ddof=0) = {rounded(numbers['std_y'])}"
    )
    print_section("Кореляція Пірсона x та y")
    links = summary["correlation"]
    items = [("overall", links["overall"]), *links["by_group"].items()]
    print_table(
        ["Набір", "pairs", "r", "status"],
        [
            (name, item["pairs"], rounded(item["r"]), item["status"])
            for name, item in items
        ],
    )
    print(f"\nЗбережено в {output_dir}: {', '.join(OUTPUT_FILES)}")


def main(argv: list[str] | None = None) -> int:
    """Прочитати, перевірити, проаналізувати і лише потім записати."""
    args = build_parser().parse_args(argv)
    try:
        if VARIANT_NUMBER not in VARIANTS:
            raise RunError(f"немає налаштувань для варіанта {VARIANT_NUMBER}")
        outcome = analyze(load_raw(args.input_dir), VARIANT_NUMBER)
        check_output_dir(args.output_dir)
        write_outputs(outcome, args.output_dir)
    except RunError as error:
        print(f"Помилка: {error}", file=sys.stderr)
        return 1
    show(outcome, args.output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
