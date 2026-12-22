from unittest.mock import Mock

import pytest
import requests

from labs.lab04 import api_client

CVE = "CVE-2099-10001"
URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"


def fake_response(status: int = 200, payload: object = None) -> Mock:
    response = Mock(spec=requests.Response)
    response.status_code = status
    response.headers = {"Content-Type": "application/json; charset=utf-8"}
    response.json.return_value = payload
    return response


def install_get(monkeypatch, **kwargs) -> Mock:
    fake_get = Mock(**kwargs)
    monkeypatch.setattr(api_client.requests, "get", fake_get)
    return fake_get


def test_fetch_uses_expected_request(monkeypatch):
    payload = {"startIndex": 0, "totalResults": 0, "vulnerabilities": []}
    response = fake_response(payload=payload)
    fake_get = install_get(monkeypatch, return_value=response)
    assert api_client.fetch_response(CVE) == payload
    fake_get.assert_called_once_with(
        URL,
        params={"cveId": CVE},
        headers={"Accept": "application/json"},
        timeout=(3.05, 10),
        allow_redirects=False,
    )
    response.raise_for_status.assert_called_once_with()


def test_fetch_sends_trimmed_key_in_header(monkeypatch):
    monkeypatch.setenv("NVD_API_KEY", "  fake-key-0000  ")
    fake_get = install_get(monkeypatch, return_value=fake_response(payload={}))
    api_client.fetch_response(CVE)
    headers = fake_get.call_args.kwargs["headers"]
    assert headers == {"Accept": "application/json", "apiKey": "fake-key-0000"}
    assert "fake-key" not in str(fake_get.call_args.kwargs["params"])


@pytest.mark.parametrize("value", ["", "   ", "\t\n"])
def test_blank_key_is_ignored(monkeypatch, value):
    monkeypatch.setenv("NVD_API_KEY", value)
    assert api_client.build_headers() == {"Accept": "application/json"}


def test_headers_without_key():
    assert api_client.build_headers() == {"Accept": "application/json"}


def test_key_is_read_at_call_time(monkeypatch):
    assert "apiKey" not in api_client.build_headers()
    monkeypatch.setenv("NVD_API_KEY", "later-key")
    assert api_client.build_headers()["apiKey"] == "later-key"


def test_http_error_is_raised(monkeypatch):
    response = fake_response(status=500)
    response.raise_for_status.side_effect = requests.HTTPError(
        "500 Server Error", response=response
    )
    install_get(monkeypatch, return_value=response)
    with pytest.raises(requests.HTTPError) as error:
        api_client.fetch_response(CVE)
    assert error.value.response.status_code == 500
    response.json.assert_not_called()


@pytest.mark.parametrize(
    "exception",
    [requests.ConnectTimeout, requests.ReadTimeout, requests.ConnectionError],
)
def test_network_errors_are_raised(monkeypatch, exception):
    install_get(monkeypatch, side_effect=exception("network down"))
    with pytest.raises(exception):
        api_client.fetch_response(CVE)


@pytest.mark.parametrize("status", [204, 301])
def test_status_other_than_200_is_rejected(monkeypatch, status):
    response = fake_response(status=status)
    install_get(monkeypatch, return_value=response)
    with pytest.raises(api_client.UnexpectedStatusError) as error:
        api_client.fetch_response(CVE)
    assert error.value.status_code == status
    response.json.assert_not_called()


def test_invalid_json_is_raised(monkeypatch):
    response = fake_response()
    response.json.side_effect = requests.exceptions.JSONDecodeError(
        "Invalid JSON", "{", 1
    )
    install_get(monkeypatch, return_value=response)
    with pytest.raises(requests.exceptions.JSONDecodeError):
        api_client.fetch_response(CVE)


def test_real_network_is_blocked():
    with pytest.raises(AttributeError):
        requests.get(URL, timeout=1)
