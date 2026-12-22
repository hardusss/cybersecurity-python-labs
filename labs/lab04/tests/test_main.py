import json
from unittest.mock import Mock

import pytest
import requests

from labs.lab04 import api_client, main
from labs.lab04.tests.factories import SAMPLE_PATH, make_metric, make_payload

CVE = "CVE-2099-10001"


@pytest.fixture
def no_network(monkeypatch) -> Mock:
    fake = Mock(side_effect=AssertionError("мережа не повинна викликатися"))
    monkeypatch.setattr(api_client, "fetch_response", fake)
    return fake


def run(capsys, *argv: str) -> tuple[int, str, str]:
    code = main.main(list(argv))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_local_file_gives_report_without_network(capsys, no_network):
    code, out, err = run(capsys, "--cve", CVE, "--input", str(SAMPLE_PATH))
    assert code == 0
    assert err == ""
    report = json.loads(out)
    assert report["variant"] == 9
    assert report["observed"] == "NETWORK"
    assert report["decision"] == "other"
    no_network.assert_not_called()


def test_network_mode_uses_client(capsys, monkeypatch):
    payload = make_payload([make_metric(7.8, "LOCAL")])
    fake = Mock(return_value=payload)
    monkeypatch.setattr(api_client, "fetch_response", fake)
    code, out, _ = run(capsys, "--cve", CVE)
    assert code == 0
    assert json.loads(out)["decision"] == "review"
    fake.assert_called_once_with(CVE)


def test_empty_search_result_is_not_an_error(capsys, monkeypatch):
    monkeypatch.setattr(
        api_client,
        "fetch_response",
        Mock(return_value={"vulnerabilities": []}),
    )
    code, out, _ = run(capsys, "--cve", CVE)
    assert code == 0
    assert json.loads(out)["decision"] == "not_found"


@pytest.mark.parametrize(
    ("exception", "text"),
    [
        (requests.ConnectTimeout("secret details"), "таймауту"),
        (requests.ConnectionError("secret details"), "з'єднатися"),
        (api_client.UnexpectedStatusError(301), "301"),
    ],
)
def test_network_failures_exit_1(capsys, monkeypatch, exception, text):
    monkeypatch.setattr(
        api_client, "fetch_response", Mock(side_effect=exception)
    )
    code, out, err = run(capsys, "--cve", CVE)
    assert code == 1
    assert out == ""
    assert text in err
    assert "secret details" not in err
    assert "Traceback" not in err


def test_http_404_is_reported_with_status(capsys, monkeypatch):
    monkeypatch.setenv("NVD_API_KEY", "fake-key-0000")
    response = Mock(spec=requests.Response)
    response.status_code = 404
    error = requests.HTTPError("404 Client Error: body", response=response)
    monkeypatch.setattr(api_client, "fetch_response", Mock(side_effect=error))
    code, out, err = run(capsys, "--cve", CVE)
    assert code == 1
    assert out == ""
    assert "404" in err
    assert "fake-key-0000" not in err
    assert "body" not in err


def test_broken_json_file_exit_1(capsys, tmp_path, no_network):
    broken = tmp_path / "broken.json"
    broken.write_text('{"vulnerabilities": [', encoding="utf-8")
    code, out, err = run(capsys, "--cve", CVE, "--input", str(broken))
    assert code == 1
    assert out == ""
    assert "JSON" in err


def test_missing_file_exit_1(capsys, tmp_path, no_network):
    missing = tmp_path / "missing.json"
    code, _, err = run(capsys, "--cve", CVE, "--input", str(missing))
    assert code == 1
    assert "не знайдено" in err


def test_non_utf8_file_exit_1(capsys, tmp_path, no_network):
    path = tmp_path / "cp1251.json"
    path.write_bytes('{"опис": 1}'.encode("cp1251"))
    code, _, err = run(capsys, "--cve", CVE, "--input", str(path))
    assert code == 1
    assert "UTF-8" in err


def test_wrong_structure_exit_1(capsys, tmp_path, no_network):
    path = tmp_path / "wrong.json"
    payload = make_payload([make_metric("9.8")])
    path.write_text(json.dumps(payload), encoding="utf-8")
    code, out, err = run(capsys, "--cve", CVE, "--input", str(path))
    assert code == 1
    assert out == ""
    assert "baseScore" in err


@pytest.mark.parametrize(
    "argv",
    [
        ["--cve", "cve-2021-44228"],
        ["--cve", "CVE-21-44228"],
        ["--cve", "CVE-2021-123"],
        ["--cve", " CVE-2021-44228"],
        ["--input", "labs/lab04/data/nvd_sample.json"],
    ],
)
def test_bad_arguments_exit_2(capsys, argv, no_network):
    with pytest.raises(SystemExit) as error:
        main.main(argv)
    assert error.value.code == 2
    assert "usage" in capsys.readouterr().err


@pytest.mark.parametrize("variant", [0, 16, True, "9", 9.0])
def test_bad_variant_exit_2(capsys, monkeypatch, no_network, variant):
    monkeypatch.setattr(main, "VARIANT_NUMBER", variant)
    code, out, err = run(capsys, "--cve", CVE, "--input", str(SAMPLE_PATH))
    assert code == 2
    assert out == ""
    assert "VARIANT_NUMBER" in err


def test_other_variant_changes_rule(capsys, monkeypatch, no_network):
    monkeypatch.setattr(main, "VARIANT_NUMBER", 1)
    code, out, _ = run(capsys, "--cve", CVE, "--input", str(SAMPLE_PATH))
    assert code == 0
    assert json.loads(out)["decision"] == "review"
