import argparse
import csv
import json
import logging
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from shared.console import print_section, print_table

DEFAULT_HEADERS_FILE = Path("labs/lab02/data/data_v09/headers.json")
DEFAULT_OUTPUT_CSV = Path("labs/lab02/data/headers_audit.csv")

HSTS_MIN_AGE = 31_536_000
LEAK_PENALTY = 10
PASS_SCORE = 85
FAIL_SCORE = 50
GRADES = ((95, "A+"), (85, "A"), (70, "B"), (55, "C"), (40, "D"))
CSV_FIELDS = (
    "url",
    "score",
    "grade",
    "status",
    "missing_headers",
    "weak_headers",
    "leaks",
)

HSTS_PATTERN = re.compile(r"max-age=(\d+)", re.IGNORECASE)
CSP_PATTERN = re.compile(r"\bdefault-src\b", re.IGNORECASE)
CSP_UNSAFE_PATTERN = re.compile(r"'unsafe-(?:inline|eval)'", re.IGNORECASE)
XFO_PATTERN = re.compile(r"DENY|SAMEORIGIN", re.IGNORECASE)
NOSNIFF_PATTERN = re.compile(r"nosniff", re.IGNORECASE)
VERSION_PATTERN = re.compile(r"[A-Za-z][\w.-]*/\d+(?:\.\d+)*")
LEAK_HEADERS = ("Server", "X-Powered-By")

logger = logging.getLogger("headers_audit")


def hsts_is_strong(value: str) -> bool:
    """Перевірити, що HSTS діє щонайменше рік."""
    match = HSTS_PATTERN.search(value)
    return match is not None and int(match[1]) >= HSTS_MIN_AGE


def csp_is_strong(value: str) -> bool:
    """Перевірити, що CSP має default-src і без unsafe."""
    return bool(CSP_PATTERN.search(value)) and not CSP_UNSAFE_PATTERN.search(
        value
    )


@dataclass(frozen=True)
class HeaderRule:
    """Правило перевірки одного заголовка безпеки."""

    name: str
    short: str
    weight: int
    is_strong: Callable[[str], bool]


RULES = (
    HeaderRule("Strict-Transport-Security", "HSTS", 25, hsts_is_strong),
    HeaderRule("Content-Security-Policy", "CSP", 25, csp_is_strong),
    HeaderRule(
        "X-Frame-Options",
        "XFO",
        15,
        lambda value: bool(XFO_PATTERN.fullmatch(value)),
    ),
    HeaderRule(
        "X-Content-Type-Options",
        "XCTO",
        15,
        lambda value: bool(NOSNIFF_PATTERN.fullmatch(value)),
    ),
)
SHORT_NAMES = {rule.name: rule.short for rule in RULES}


@dataclass
class HeaderAudit:
    """Результат аудиту одного ресурсу."""

    url: str
    score: int = 100
    missing: list[str] = field(default_factory=list)
    weak: list[str] = field(default_factory=list)
    leaks: list[str] = field(default_factory=list)
    status: str = "PASS"

    @property
    def grade(self) -> str:
        """Літерна оцінка за кількістю балів."""
        return next((g for limit, g in GRADES if self.score >= limit), "F")

    def as_row(self) -> dict[str, object]:
        """Повернути рядок для CSV-звіту."""
        return {
            "url": self.url,
            "score": self.score,
            "grade": self.grade,
            "status": self.status,
            "missing_headers": "; ".join(self.missing),
            "weak_headers": "; ".join(self.weak),
            "leaks": "; ".join(self.leaks),
        }


def find_leaks(headers: dict[str, str]) -> list[str]:
    """Знайти витоки версій і технологій у Server і X-Powered-By."""
    leaks = []
    for name in LEAK_HEADERS:
        value = headers.get(name.lower())
        if value is None:
            continue
        if VERSION_PATTERN.search(value):
            leaks.append(f"version in {name}: {value}")
        elif name == "X-Powered-By":
            leaks.append(f"tech stack in {name}: {value}")
    return leaks


def resolve_status(audit: HeaderAudit, strict: bool) -> str:
    """Визначити статус PASS, WARN або FAIL."""
    has_findings = bool(audit.missing or audit.weak or audit.leaks)
    if strict:
        return "FAIL" if has_findings else "PASS"
    if audit.score < FAIL_SCORE:
        return "FAIL"
    if audit.missing or audit.weak or audit.score < PASS_SCORE:
        return "WARN"
    return "PASS"


def audit_resource(
    url: str, raw_headers: dict[str, str], strict: bool = False
) -> HeaderAudit:
    """Перевірити заголовки одного ресурсу і порахувати бали."""
    headers = {
        name.lower(): str(value).strip() for name, value in raw_headers.items()
    }
    audit = HeaderAudit(url)
    penalty = 0
    for rule in RULES:
        value = headers.get(rule.name.lower())
        if value is None:
            audit.missing.append(rule.name)
            penalty += rule.weight
        elif not rule.is_strong(value):
            audit.weak.append(f"{rule.name}: {value}")
            penalty += rule.weight // 2
    audit.leaks = find_leaks(headers)
    penalty += LEAK_PENALTY * len(audit.leaks)
    audit.score = max(0, 100 - penalty)
    audit.status = resolve_status(audit, strict)
    return audit


def load_headers(path: Path) -> list[tuple[str, dict[str, str]]]:
    """Прочитати JSON і перевірити його структуру."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("очікується JSON-масив ресурсів")
    resources = []
    for index, item in enumerate(data, start=1):
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("url"), str)
            or not isinstance(item.get("headers"), dict)
        ):
            raise ValueError(f"запис #{index} не має полів url і headers")
        resources.append((item["url"], item["headers"]))
    return resources


def save_csv(audits: list[HeaderAudit], path: Path) -> None:
    """Зберегти результати аудиту в CSV."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(audit.as_row() for audit in audits)


def print_report(audits: list[HeaderAudit]) -> None:
    """Вивести таблицю результатів і знайдені проблеми."""
    print()
    print_table(
        ("Target Resource", "Score", "Status", "Missing Security Headers"),
        [
            (
                audit.url,
                f"{audit.score}/100 ({audit.grade})",
                audit.status,
                ", ".join(SHORT_NAMES[name] for name in audit.missing)
                or "None",
            )
            for audit in audits
        ],
    )

    print_findings(
        "Weak Header Values",
        [f"[WEAK] {a.url} {item}" for a in audits for item in a.weak],
    )
    print_findings(
        "Server Software Leak Alerts",
        [f"[LEAK] {a.url} leaks {item}" for a in audits for item in a.leaks],
    )
    print()


def print_findings(title: str, lines: list[str]) -> None:
    """Вивести розділ зі списком зауважень."""
    print_section(title)
    print("\n".join(lines) or "None")


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Додати аргументи командного рядка аудитора."""
    parser.add_argument(
        "--headers-file",
        type=Path,
        default=DEFAULT_HEADERS_FILE,
        help="JSON-файл з HTTP-заголовками відповідей",
    )
    parser.add_argument(
        "--output-csv",
        type=Path,
        default=DEFAULT_OUTPUT_CSV,
        help="куди зберегти результати аудиту",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="будь-яке зауваження дає FAIL, код виходу 1",
    )
    parser.add_argument(
        "--log-level",
        type=str.upper,
        default="INFO",
        choices=("DEBUG", "INFO", "WARNING", "ERROR"),
        help="рівень логування",
    )


def run(args: argparse.Namespace) -> int:
    """Виконати аудит і повернути код виходу."""
    logging.basicConfig(
        level=args.log_level, format="[%(levelname)s] %(message)s"
    )
    logger.info("Auditing HTTP response headers from %s", args.headers_file)
    try:
        resources = load_headers(args.headers_file)
    except FileNotFoundError:
        logger.error("File not found: %s", args.headers_file)
        return 2
    except json.JSONDecodeError as error:
        logger.error("Invalid JSON in %s: %s", args.headers_file, error)
        return 2
    except ValueError as error:
        logger.error("Unexpected structure: %s", error)
        return 2
    except OSError as error:
        logger.error("Cannot read %s: %s", args.headers_file, error)
        return 2

    audits = [
        audit_resource(url, headers, args.strict) for url, headers in resources
    ]
    for audit in audits:
        logger.debug("%s score=%s", audit.url, audit.score)
        if audit.missing:
            logger.warning(
                "%s is missing: %s", audit.url, ", ".join(audit.missing)
            )
    print_report(audits)

    try:
        save_csv(audits, args.output_csv)
    except OSError as error:
        logger.error("Cannot write report %s: %s", args.output_csv, error)
        return 2
    logger.info("Header audit report saved to %s", args.output_csv)

    if args.strict and any(audit.status == "FAIL" for audit in audits):
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    """Розібрати аргументи і запустити аудит."""
    parser = argparse.ArgumentParser(
        prog="python -m labs.lab02.task2",
        description="Аудитор безпеки HTTP-заголовків відповідей",
    )
    add_arguments(parser)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
