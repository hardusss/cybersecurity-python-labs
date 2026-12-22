from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from labs.lab05.parsing import RAW_COLUMNS

GROUPS = ("group-1", "group-2", "group-3", "group-4")
MISSING_Y = frozenset({"", "—"})
DATE_PATTERN = r"\d{4}-\d{2}-\d{2}"
DATE_FORMAT = "%Y-%m-%d"
MIN_PAIRS = 3
SUMMARY_COLUMNS = (
    "group",
    "rows",
    "known_y",
    "missing_y",
    "mean_y",
    "median_y",
    "above_count",
)


class CalculationError(ValueError):
    """Обчислення дало NaN або нескінченність там, де їх бути не може."""


@dataclass(frozen=True)
class CleaningResult:
    """Чиста таблиця, відхилені рядки і кількість видалених повторів."""

    clean: pd.DataFrame
    rejected: pd.DataFrame
    duplicate_count: int

    def quality(self, raw_count: int) -> dict[str, int]:
        """Порахувати показники якості і перевірити їх баланс."""
        quality = {
            "raw_count": raw_count,
            "rejected_count": len(self.rejected),
            "duplicate_count": self.duplicate_count,
            "clean_count": len(self.clean),
            "missing_y_count": int(self.clean["y"].isna().sum()),
        }
        lost = (
            quality["rejected_count"]
            + quality["duplicate_count"]
            + quality["clean_count"]
        )
        if lost != raw_count:
            raise CalculationError(
                f"баланс рядків порушено: {raw_count} != {lost}"
            )
        return quality


def to_number(text: pd.Series) -> pd.Series:
    """Перетворити текст з комою або крапкою на float, помилки на NaN."""
    normalized = text.str.strip().str.replace(",", ".", regex=False)
    return pd.to_numeric(normalized, errors="coerce").astype(float)


def _reasons(raw: pd.DataFrame) -> tuple[pd.Series, pd.DataFrame]:
    record_id = raw["record_id"].str.strip()
    date_text = raw["observed_at"].str.strip()
    dates = pd.to_datetime(date_text, format=DATE_FORMAT, errors="coerce")
    x = to_number(raw["x"])
    y_text = raw["y"].str.strip()
    y = to_number(y_text)
    y_missing = y_text.isin(MISSING_Y)
    checks = [
        (record_id == "", "порожній record_id"),
        (
            ~date_text.str.fullmatch(DATE_PATTERN) | dates.isna(),
            "observed_at не є реальною датою YYYY-MM-DD",
        ),
        (~raw["group"].str.strip().isin(GROUPS), "невідома група"),
        (x.isna(), "x не є числом"),
        (np.isinf(x), "x нескінченний"),
        (x < 0, "x від'ємний"),
        (y.isna() & ~y_missing, "y не є числом"),
        (np.isinf(y), "y нескінченний"),
        (y < 0, "y від'ємний"),
    ]
    reason = pd.Series("", index=raw.index, dtype=object)
    for mask, text in reversed(checks):
        reason = reason.mask(mask.fillna(False).astype(bool), text)
    typed = pd.DataFrame(
        {
            "source_file": raw["source_file"],
            "card_index": raw["card_index"],
            "record_id": record_id,
            "observed_at": dates,
            "group": raw["group"].str.strip(),
            "x": x,
            "y": y,
        }
    )
    return reason, typed


def clean_data(raw: pd.DataFrame) -> CleaningResult:
    """Відхилити непридатні рядки і прибрати повтори record_id.

    Рядки мають іти в порядку карток page_1.html, потім page_2.html:
    з повторів залишається перша поява.
    """
    text = raw.loc[:, list(RAW_COLUMNS)].copy()
    for column in ("record_id", "observed_at", "group", "x", "y"):
        text[column] = text[column].fillna("").astype(str)
    reason, typed = _reasons(text)
    bad = reason != ""
    rejected = text.loc[bad].assign(reason=reason[bad])
    valid = typed.loc[~bad]
    unique = valid.drop_duplicates(subset="record_id", keep="first")
    return CleaningResult(
        clean=unique.reset_index(drop=True),
        rejected=rejected.reset_index(drop=True),
        duplicate_count=len(valid) - len(unique),
    )


def group_summary(clean: pd.DataFrame, threshold: float) -> pd.DataFrame:
    """Зведення по групах: кількості, середнє, медіана, y >= T."""
    summary = (
        clean.groupby("group", sort=True)
        .agg(
            rows=("y", "size"),
            known_y=("y", "count"),
            mean_y=("y", "mean"),
            median_y=("y", "median"),
            above_count=("y", lambda y: int((y >= threshold).sum())),
        )
        .reset_index()
    )
    summary["missing_y"] = summary["rows"] - summary["known_y"]
    return summary.loc[:, list(SUMMARY_COLUMNS)]


def numpy_summary(clean: pd.DataFrame) -> dict[str, float | None]:
    """Середнє і стандартне відхилення (ddof=0) усіх відомих y."""
    values = clean["y"].dropna().to_numpy(dtype=float)
    if values.size == 0:
        return {"mean_y": None, "std_y": None}
    if not np.all(np.isfinite(values)):
        raise CalculationError("у y є нескінченні значення")
    mean = float(np.mean(values))
    std = float(np.std(values, ddof=0))
    if not (np.isfinite(mean) and np.isfinite(std)):
        raise CalculationError(
            "середнє або стандартне відхилення не скінченне"
        )
    return {"mean_y": mean, "std_y": std}


def correlation(x: pd.Series, y: pd.Series) -> dict[str, Any]:
    """Коефіцієнт Пірсона для повних пар (x, y) і його статус."""
    complete = x.notna() & y.notna()
    pairs = int(complete.sum())
    if pairs < MIN_PAIRS:
        return {"pairs": pairs, "r": None, "status": "insufficient_data"}
    xs = x[complete].to_numpy(dtype=float)
    ys = y[complete].to_numpy(dtype=float)
    if np.ptp(xs) == 0 or np.ptp(ys) == 0:
        return {"pairs": pairs, "r": None, "status": "constant_input"}
    r = float(stats.pearsonr(xs, ys).statistic)
    if not np.isfinite(r):
        raise CalculationError("коефіцієнт кореляції не скінченний")
    return {"pairs": pairs, "r": r, "status": "ok"}


def correlations(clean: pd.DataFrame) -> dict[str, Any]:
    """Кореляція для всього набору і окремо для кожної групи."""
    return {
        "overall": correlation(clean["x"], clean["y"]),
        "by_group": {
            group: correlation(part["x"], part["y"])
            for group, part in clean.groupby("group", sort=True)
        },
    }


def build_summary(
    variant: int,
    threshold: float,
    quality: dict[str, int],
    numbers: dict[str, float | None],
    links: dict[str, Any],
) -> dict[str, Any]:
    """Зібрати вміст summary.json з числами Python і None."""
    return {
        "variant": variant,
        "threshold": threshold,
        "quality": quality,
        "numpy_summary": numbers,
        "correlation": links,
    }
