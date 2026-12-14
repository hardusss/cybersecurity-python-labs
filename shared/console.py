from collections.abc import Iterable, Sequence

from shared.student import GROUP_NAME, STUDENT_NAME, VARIANT_NUMBER


def print_section(title: str) -> None:
    """Вивести заголовок розділу."""
    print(f"\n=== {title} ===")


def print_student() -> None:
    """Вивести ПІБ, групу і варіант."""
    print(
        f"Студент: {STUDENT_NAME} | Група: {GROUP_NAME} | "
        f"Варіант: {VARIANT_NUMBER}"
    )


def print_table(
    headers: Sequence[str], rows: Iterable[Sequence[object]]
) -> None:
    """Вивести таблицю з вирівняними стовпцями."""
    cells = [[str(value) for value in row] for row in rows]
    widths = [
        max([len(header), *(len(row[index]) for row in cells)])
        for index, header in enumerate(headers)
    ]

    def render(values: Sequence[str]) -> str:
        return " | ".join(
            value.ljust(width)
            for value, width in zip(values, widths, strict=True)
        ).rstrip()

    print(render(headers))
    print("-+-".join("-" * width for width in widths))
    for row in cells:
        print(render(row))
