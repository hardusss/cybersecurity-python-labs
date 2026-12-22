from dataclasses import dataclass


@dataclass(frozen=True)
class VariantSettings:
    """Предметна сфера, зміст x і y та поріг T для y."""

    domain: str
    unit: str
    x_label: str
    y_label: str
    threshold: float


VARIANTS: dict[int, VariantSettings] = {
    9: VariantSettings(
        domain="Погода",
        unit="добове спостереження станції",
        x_label="Кількість опадів, мм",
        y_label="Швидкість вітру, м/с",
        threshold=15,
    ),
}
