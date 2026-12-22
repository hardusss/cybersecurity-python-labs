import copy
import math

import pytest

from labs.lab04.analysis import build_report, extract_record
from labs.lab04.tests.factories import SAMPLE_CVE, make_metric, make_payload

VARIANT = 9


def decide(payload: dict) -> dict:
    record = extract_record(payload, SAMPLE_CVE)
    return build_report(record, SAMPLE_CVE, VARIANT)


@pytest.mark.parametrize(
    ("score", "vector", "expected"),
    [
        (4.9, "LOCAL", "other"),
        (5.0, "LOCAL", "review"),
        (5.1, "LOCAL", "review"),
        (7.8, "LOCAL", "review"),
        (9.8, "NETWORK", "other"),
        (5.0, "PHYSICAL", "other"),
    ],
)
def test_rule_around_threshold(score, vector, expected):
    report = decide(make_payload([make_metric(score, vector)]))
    assert report["decision"] == expected
    assert report["score"] == score
    assert report["observed"] == vector


def test_sample_file_gives_other_for_variant_9(sample_payload):
    report = decide(sample_payload)
    assert report == {
        "cve_id": "CVE-2099-10001",
        "variant": 9,
        "description": "Synthetic vulnerability for offline API testing.",
        "vuln_status": "Analyzed",
        "cvss_version": "3.1",
        "score": 9.8,
        "score_source": "nvd@nist.gov",
        "vector": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
        "rule": {
            "threshold": 5.0,
            "field": "attackVector",
            "expected": "LOCAL",
        },
        "observed": "NETWORK",
        "decision": "other",
    }


def test_not_found_keeps_only_request_fields():
    report = decide({"vulnerabilities": []})
    assert report["decision"] == "not_found"
    assert report["rule"]["expected"] == "LOCAL"
    for key in ("description", "vuln_status", "score", "observed", "vector"):
        assert report[key] is None


def test_rejected_ignores_high_score():
    payload = make_payload([make_metric(9.9)], status="Rejected")
    report = decide(payload)
    assert report["decision"] == "rejected"
    assert report["vuln_status"] == "Rejected"
    assert report["description"] == "Synthetic local vulnerability."
    assert report["score"] is None
    assert report["observed"] is None


def test_rejected_does_not_validate_broken_metrics():
    payload = make_payload(status="Rejected")
    payload["vulnerabilities"][0]["cve"]["metrics"] = None
    assert decide(payload)["decision"] == "rejected"


def test_missing_status_means_insufficient_data():
    report = decide(make_payload([make_metric(9.0)], status=...))
    assert report["decision"] == "insufficient_data"
    assert report["vuln_status"] is None
    assert report["score"] is None


@pytest.mark.parametrize(
    "change",
    [
        lambda cve: cve.pop("metrics"),
        lambda cve: cve["metrics"].pop("cvssMetricV31"),
        lambda cve: cve["metrics"].update(cvssMetricV31=[]),
    ],
    ids=["no-metrics", "no-v31", "empty-v31"],
)
def test_missing_score_means_insufficient_data(change):
    payload = make_payload([make_metric()])
    change(payload["vulnerabilities"][0]["cve"])
    report = decide(payload)
    assert report["decision"] == "insufficient_data"
    assert report["vuln_status"] == "Analyzed"
    assert report["score"] is None


def test_missing_variant_field_means_insufficient_data():
    report = decide(make_payload([make_metric(8.0, attack_vector=...)]))
    assert report["decision"] == "insufficient_data"
    assert report["score"] == 8.0
    assert report["observed"] is None


@pytest.mark.parametrize("value", [None, "local", "REMOTE", 1, ["LOCAL"]])
def test_bad_variant_field_raises(value):
    record = extract_record(
        make_payload([make_metric(8.0, value)]), SAMPLE_CVE
    )
    with pytest.raises(ValueError):
        build_report(record, SAMPLE_CVE, VARIANT)


@pytest.mark.parametrize(
    "score", ["9.8", True, None, math.inf, math.nan, -0.1, 10.5]
)
def test_bad_score_raises(score):
    with pytest.raises(ValueError):
        extract_record(make_payload([make_metric(score)]), SAMPLE_CVE)


@pytest.mark.parametrize(
    "change",
    [
        lambda cve: cve.update(metrics=None),
        lambda cve: cve.update(metrics=[]),
        lambda cve: cve["metrics"].update(cvssMetricV31=None),
        lambda cve: cve["metrics"].update(cvssMetricV31={"type": "Primary"}),
        lambda cve: cve["metrics"]["cvssMetricV31"].append("Primary"),
        lambda cve: cve["metrics"]["cvssMetricV31"][0].update(cvssData=None),
        lambda cve: cve["metrics"]["cvssMetricV31"][0].update(source=""),
        lambda cve: cve["metrics"]["cvssMetricV31"][0]["cvssData"].update(
            version="3.0"
        ),
        lambda cve: cve.update(vulnStatus=""),
        lambda cve: cve.update(descriptions={"lang": "en"}),
        lambda cve: cve.update(id="CVE-2099-99999"),
    ],
    ids=[
        "metrics-null",
        "metrics-list",
        "v31-null",
        "v31-dict",
        "v31-item-str",
        "cvssdata-null",
        "empty-source",
        "version-3.0",
        "empty-status",
        "descriptions-dict",
        "other-id",
    ],
)
def test_broken_structure_raises(change):
    payload = make_payload([make_metric()])
    change(payload["vulnerabilities"][0]["cve"])
    with pytest.raises(ValueError):
        extract_record(payload, SAMPLE_CVE)


@pytest.mark.parametrize(
    "payload",
    [[], {"vulnerabilities": None}, {"vulnerabilities": [{}, {}]}],
    ids=["list", "null", "two-items"],
)
def test_bad_wrapper_raises(payload):
    with pytest.raises(ValueError):
        extract_record(payload, SAMPLE_CVE)


def test_primary_wins_over_earlier_secondary():
    metrics = [
        make_metric(9.0, "LOCAL", "Secondary", "vendor@example.com"),
        make_metric(4.4, "LOCAL", "Primary", "nvd@nist.gov"),
    ]
    report = decide(make_payload(metrics))
    assert report["score"] == 4.4
    assert report["score_source"] == "nvd@nist.gov"
    assert report["decision"] == "other"


def test_first_metric_used_without_primary():
    metrics = [
        make_metric(6.1, "LOCAL", "Secondary", "first@example.com"),
        make_metric(9.0, "NETWORK", "Secondary", "second@example.com"),
    ]
    report = decide(make_payload(metrics))
    assert report["score_source"] == "first@example.com"
    assert report["decision"] == "review"


def test_payload_is_not_modified(sample_payload):
    before = copy.deepcopy(sample_payload)
    decide(sample_payload)
    assert sample_payload == before


def test_optional_fields_become_null():
    metric = make_metric(5.5)
    del metric["source"]
    del metric["cvssData"]["vectorString"]
    del metric["cvssData"]["version"]
    payload = make_payload([metric])
    del payload["vulnerabilities"][0]["cve"]["descriptions"]
    report = decide(payload)
    assert report["decision"] == "review"
    assert report["score_source"] is None
    assert report["vector"] is None
    assert report["cvss_version"] is None
    assert report["description"] is None


def test_unknown_variant_raises():
    with pytest.raises(ValueError):
        build_report(None, SAMPLE_CVE, 16)
