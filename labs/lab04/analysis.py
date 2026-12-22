import math
from dataclasses import dataclass
from typing import Any

AV_VALUES = frozenset({"NETWORK", "ADJACENT_NETWORK", "LOCAL", "PHYSICAL"})
LOW_HIGH = frozenset({"LOW", "HIGH"})
NONE_LOW_HIGH = frozenset({"NONE", "LOW", "HIGH"})

ALLOWED_VALUES: dict[str, frozenset[str]] = {
    "attackVector": AV_VALUES,
    "attackComplexity": LOW_HIGH,
    "privilegesRequired": NONE_LOW_HIGH,
    "userInteraction": frozenset({"NONE", "REQUIRED"}),
    "scope": frozenset({"UNCHANGED", "CHANGED"}),
    "confidentialityImpact": NONE_LOW_HIGH,
    "integrityImpact": NONE_LOW_HIGH,
    "availabilityImpact": NONE_LOW_HIGH,
}

SCORE_MIN = 0.0
SCORE_MAX = 10.0
CVSS_VERSION = "3.1"
REJECTED = "Rejected"


@dataclass(frozen=True)
class Rule:
    """Правило варіанта: score >= threshold і field == expected."""

    threshold: float
    field: str
    expected: str

    def as_dict(self) -> dict[str, Any]:
        """Подати правило у вигляді об'єкта для звіту."""
        return {
            "threshold": self.threshold,
            "field": self.field,
            "expected": self.expected,
        }


RULES: dict[int, Rule] = {
    1: Rule(7.0, "attackVector", "NETWORK"),
    2: Rule(8.0, "attackComplexity", "LOW"),
    3: Rule(7.0, "privilegesRequired", "NONE"),
    4: Rule(8.0, "userInteraction", "NONE"),
    5: Rule(7.0, "confidentialityImpact", "HIGH"),
    6: Rule(7.0, "integrityImpact", "HIGH"),
    7: Rule(7.0, "availabilityImpact", "HIGH"),
    8: Rule(9.0, "scope", "CHANGED"),
    9: Rule(5.0, "attackVector", "LOCAL"),
    10: Rule(6.0, "privilegesRequired", "LOW"),
    11: Rule(6.0, "userInteraction", "REQUIRED"),
    12: Rule(6.0, "confidentialityImpact", "LOW"),
    13: Rule(6.0, "integrityImpact", "LOW"),
    14: Rule(6.0, "availabilityImpact", "LOW"),
    15: Rule(8.0, "attackComplexity", "HIGH"),
}


@dataclass(frozen=True)
class CvssMetric:
    """Вибрана оцінка CVSS v3.1.

    score - перевірене число від 0 до 10; source, version і vector -
    непорожні рядки або None, якщо поля немає; cvss_data - копія словника
    cvssData, з якої build_report бере поле свого варіанта.
    """

    score: float
    source: str | None
    version: str | None
    vector: str | None
    cvss_data: dict[str, Any]


@dataclass(frozen=True)
class CveRecord:
    """Внутрішній запис про CVE після перевірки відповіді NVD.

    vuln_status - статус NVD або None, description - перший непорожній
    англійський опис або None. metric - вибрана оцінка v3.1 або None,
    якщо оцінки немає або статус Rejected чи відсутній (тоді оцінки не
    аналізуються).
    """

    cve_id: str
    vuln_status: str | None
    description: str | None
    metric: CvssMetric | None


def _optional_text(container: dict[str, Any], key: str, where: str) -> Any:
    if key not in container:
        return None
    value = container[key]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{where}.{key} має бути непорожнім рядком")
    return value


def _english_description(cve: dict[str, Any]) -> str | None:
    if "descriptions" not in cve:
        return None
    descriptions = cve["descriptions"]
    if not isinstance(descriptions, list):
        raise ValueError("cve.descriptions має бути списком")
    found = None
    for item in descriptions:
        if not isinstance(item, dict):
            raise ValueError("елемент descriptions має бути об'єктом")
        lang, value = item.get("lang"), item.get("value")
        if not isinstance(lang, str) or not isinstance(value, str):
            raise ValueError("lang і value в descriptions мають бути рядками")
        if found is None and lang == "en" and value.strip():
            found = value.strip()
    return found


def _check_score(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError("baseScore має бути числом")
    if not math.isfinite(value) or not SCORE_MIN <= value <= SCORE_MAX:
        raise ValueError("baseScore має бути скінченним числом від 0 до 10")
    return float(value)


def _select_metric(cve: dict[str, Any]) -> CvssMetric | None:
    if "metrics" not in cve:
        return None
    metrics = cve["metrics"]
    if not isinstance(metrics, dict):
        raise ValueError("cve.metrics має бути об'єктом")
    if "cvssMetricV31" not in metrics:
        return None
    items = metrics["cvssMetricV31"]
    if not isinstance(items, list):
        raise ValueError("metrics.cvssMetricV31 має бути списком")
    if not items:
        return None
    if not all(isinstance(item, dict) for item in items):
        raise ValueError("елементи cvssMetricV31 мають бути об'єктами")
    chosen = next(
        (item for item in items if item.get("type") == "Primary"), items[0]
    )
    data = chosen.get("cvssData")
    if not isinstance(data, dict):
        raise ValueError("cvssData має бути об'єктом")
    if "baseScore" not in data:
        raise ValueError("у cvssData немає baseScore")
    version = _optional_text(data, "version", "cvssData")
    if version is not None and version != CVSS_VERSION:
        raise ValueError(f"cvssData.version має бути {CVSS_VERSION}")
    return CvssMetric(
        score=_check_score(data["baseScore"]),
        source=_optional_text(chosen, "source", "cvssMetricV31"),
        version=version,
        vector=_optional_text(data, "vectorString", "cvssData"),
        cvss_data=dict(data),
    )


def extract_record(payload: Any, cve_id: str) -> CveRecord | None:
    """Перевірити відповідь NVD і повернути CveRecord або None.

    None означає порожній результат пошуку. Порушення структури, типів
    чи допустимих значень піднімає ValueError. payload не змінюється.
    """
    if not isinstance(payload, dict):
        raise ValueError("відповідь має бути JSON-об'єктом")
    vulnerabilities = payload.get("vulnerabilities")
    if not isinstance(vulnerabilities, list):
        raise ValueError("vulnerabilities має бути списком")
    if not vulnerabilities:
        return None
    if len(vulnerabilities) > 1:
        raise ValueError("для одного cveId очікується не більше 1 запису")
    item = vulnerabilities[0]
    if not isinstance(item, dict) or not isinstance(item.get("cve"), dict):
        raise ValueError("елемент vulnerabilities має містити об'єкт cve")
    cve = item["cve"]
    if cve.get("id") != cve_id:
        raise ValueError("cve.id не збігається із запитаним ідентифікатором")
    status = _optional_text(cve, "vulnStatus", "cve")
    description = _english_description(cve)
    analyze = status is not None and status != REJECTED
    return CveRecord(
        cve_id=cve_id,
        vuln_status=status,
        description=description,
        metric=_select_metric(cve) if analyze else None,
    )


def build_report(
    record: CveRecord | None, cve_id: str, variant: int
) -> dict[str, Any]:
    """Застосувати правило варіанта і повернути словник звіту."""
    if variant not in RULES:
        raise ValueError(f"невідомий номер варіанта {variant}")
    rule = RULES[variant]
    report: dict[str, Any] = {
        "cve_id": cve_id,
        "variant": variant,
        "description": None,
        "vuln_status": None,
        "cvss_version": None,
        "score": None,
        "score_source": None,
        "vector": None,
        "rule": rule.as_dict(),
        "observed": None,
        "decision": "not_found",
    }
    if record is None:
        return report
    report["description"] = record.description
    report["vuln_status"] = record.vuln_status
    if record.vuln_status == REJECTED:
        report["decision"] = "rejected"
        return report
    metric = record.metric
    if record.vuln_status is None or metric is None:
        report["decision"] = "insufficient_data"
        return report
    report["cvss_version"] = metric.version
    report["score"] = metric.score
    report["score_source"] = metric.source
    report["vector"] = metric.vector
    if rule.field not in metric.cvss_data:
        report["decision"] = "insufficient_data"
        return report
    observed = metric.cvss_data[rule.field]
    if not isinstance(observed, str) or (
        observed not in ALLOWED_VALUES[rule.field]
    ):
        raise ValueError(f"недопустиме значення cvssData.{rule.field}")
    report["observed"] = observed
    matches = metric.score >= rule.threshold and observed == rule.expected
    report["decision"] = "review" if matches else "other"
    return report
