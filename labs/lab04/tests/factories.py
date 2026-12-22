import copy
from pathlib import Path
from typing import Any

SAMPLE_CVE = "CVE-2099-10001"
SAMPLE_PATH = Path(__file__).resolve().parents[1] / "data" / "nvd_sample.json"


def make_metric(
    score: object = 7.8,
    attack_vector: object = "LOCAL",
    metric_type: str = "Primary",
    source: str = "nvd@nist.gov",
) -> dict[str, Any]:
    """Скласти один елемент cvssMetricV31 із заданою оцінкою і вектором."""
    data: dict[str, Any] = {
        "version": "3.1",
        "vectorString": "CVSS:3.1/AV:L/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H",
        "baseScore": score,
        "attackComplexity": "LOW",
    }
    if attack_vector is not ...:
        data["attackVector"] = attack_vector
    return {"source": source, "type": metric_type, "cvssData": data}


def make_payload(
    metrics: list[dict[str, Any]] | None = None,
    status: object = "Analyzed",
    cve_id: str = SAMPLE_CVE,
) -> dict[str, Any]:
    """Скласти відповідь NVD з одним записом і заданими оцінками v3.1."""
    cve: dict[str, Any] = {
        "id": cve_id,
        "descriptions": [
            {"lang": "es", "value": "Descripción sintética."},
            {"lang": "en", "value": "  "},
            {"lang": "en", "value": "Synthetic local vulnerability."},
        ],
        "metrics": {"cvssMetricV31": copy.deepcopy(metrics or [])},
    }
    if status is not ...:
        cve["vulnStatus"] = status
    return {"vulnerabilities": [{"cve": cve}]}
