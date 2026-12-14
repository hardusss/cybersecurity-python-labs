import random
import string
from collections import Counter

from shared.console import print_section, print_student, print_table

passwords = [
    "Digital@F0r3nsics",
    "plain",
    "Encrypt10n@Key",
    "member",
    "Security@Audit2023",
    "regular",
    "Hack3r@D3fense",
    "ordinary",
    "Threat@Intel",
    "usual",
]
criteria = {
    "min_length": 8,
    "require_digits": True,
    "require_upper": True,
    "require_special": True,
}
forbidden_passwords = {
    "plain",
    "member",
    "regular",
    "ordinary",
    "usual",
    "user",
}

DUPLICATES_COUNT = 3
VERY_STRONG_EXTRA_LENGTH = 4
SPECIAL_CHARS = frozenset(string.punctuation)

FORBIDDEN = "Заборонений"
WEAK = "Слабкий"
MEDIUM = "Середній"
STRONG = "Сильний"
VERY_STRONG = "Дуже сильний"
RATINGS = (FORBIDDEN, WEAK, MEDIUM, STRONG, VERY_STRONG)
TABLE_HEADERS = (
    "№",
    "Пароль",
    "Довж.",
    "Цифра",
    "Велика",
    "Мала",
    "Спец.",
    "Разів",
    "Оцінка",
)


def add_duplicates(
    items: list[str], count: int = DUPLICATES_COUNT
) -> tuple[list[str], list[int]]:
    """Додати в кінець списку копії випадкових паролів."""
    indexes = random.sample(range(len(items)), count)
    return items + [items[index] for index in indexes], indexes


def char_groups(password: str) -> dict[str, bool]:
    """Визначити, які групи символів є в паролі."""
    return {
        "digit": any(char.isdigit() for char in password),
        "upper": any(char.isupper() for char in password),
        "lower": any(char.islower() for char in password),
        "special": any(char in SPECIAL_CHARS for char in password),
    }


def meets_all_criteria(
    password: str, groups: dict[str, bool], rules: dict
) -> bool:
    """Перевірити довжину і всі ввімкнені вимоги до символів."""
    return (
        len(password) >= rules["min_length"]
        and (groups["digit"] or not rules["require_digits"])
        and (groups["upper"] or not rules["require_upper"])
        and (groups["special"] or not rules["require_special"])
    )


def rate_password(
    password: str,
    groups: dict[str, bool],
    occurrences: int,
    rules: dict,
    forbidden: set[str],
) -> str:
    """Повернути оцінку пароля за правилами завдання."""
    min_length = rules["min_length"]
    if password.lower() in forbidden or len(password) < min_length:
        return FORBIDDEN
    if meets_all_criteria(password, groups, rules):
        is_long = len(password) >= min_length + VERY_STRONG_EXTRA_LENGTH
        return VERY_STRONG if is_long and occurrences == 1 else STRONG
    if sum(groups.values()) >= 2:
        return MEDIUM
    return WEAK


def analyze(
    items: list[str], rules: dict, forbidden: set[str]
) -> list[tuple[str, dict[str, bool], int, str]]:
    """Оцінити кожен пароль списку з урахуванням повторів."""
    occurrences = Counter(items)
    report = []
    for password in items:
        groups = char_groups(password)
        count = occurrences[password]
        rating = rate_password(password, groups, count, rules, forbidden)
        report.append((password, groups, count, rating))
    return report


def main() -> None:
    """Вивести таблицю оцінок і підсумок."""
    print_section("Завдання 1. Аналізатор надійності паролів")
    print_student()

    all_passwords, indexes = add_duplicates(passwords)
    print(
        f"Критерії: довжина від {criteria['min_length']}, цифра, "
        "велика літера, спецсимвол"
    )
    print(f"Дублікати додано за індексами: {indexes}\n")

    rows = [
        (
            number,
            password,
            len(password),
            *("+" if present else "-" for present in groups.values()),
            count,
            rating,
        )
        for number, (password, groups, count, rating) in enumerate(
            analyze(all_passwords, criteria, forbidden_passwords), start=1
        )
    ]

    print_table(TABLE_HEADERS, rows)

    summary = Counter(row[-1] for row in rows)
    print("\nПідсумок:")
    for rating in RATINGS:
        print(f"  {rating:<13}: {summary[rating]}")


if __name__ == "__main__":
    main()
