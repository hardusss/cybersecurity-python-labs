import argparse
import json
import sys
import urllib.error
import urllib.request

DEFAULT_URL = "http://127.0.0.1:8000"
PREVIEW_LENGTH = 150

results: list[tuple[str, str, int, int]] = []


def record(code: str, category_id: int = 1, **changes: object) -> dict:
    """Сформувати тіло запиту для створення запису."""
    return {
        "code": code,
        "title": f"Перевірка API {code}",
        "category_id": category_id,
        "value": 10.0,
        "status": "new",
    } | changes


class Client:
    """Простий HTTP-клієнт до API на urllib."""

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def send(
        self,
        method: str,
        path: str,
        body: object = None,
        raw: str | None = None,
    ) -> tuple[int, object]:
        """Надіслати запит і повернути код і тіло відповіді."""
        data = raw if raw is not None else body
        payload = None
        if data is not None:
            text = data if isinstance(data, str) else json.dumps(data)
            payload = text.encode()
        request = urllib.request.Request(
            self.base_url + path,
            data=payload,
            method=method,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                status, content = response.status, response.read()
        except urllib.error.HTTPError as error:
            status, content = error.code, error.read()
        try:
            return status, json.loads(content) if content else None
        except ValueError:
            return status, content.decode(errors="replace")

    def all_codes(self) -> list[str]:
        """Зібрати code усіх записів, проходячи сторінки."""
        codes, offset = [], 0
        while True:
            _, page = self.send("GET", f"/records?limit=100&offset={offset}")
            codes += [item["code"] for item in page]
            if len(page) < 100:
                return codes
            offset += 100


def preview(payload: object) -> str:
    """Скоротити відповідь для виводу в консоль."""
    if isinstance(payload, dict) and isinstance(payload.get("detail"), list):
        payload = [
            {"loc": item["loc"], "msg": item["msg"]}
            for item in payload["detail"]
        ]
    text = json.dumps(payload, ensure_ascii=False)
    if len(text) > PREVIEW_LENGTH:
        return text[:PREVIEW_LENGTH] + "..."
    return text


def check(
    client: Client,
    scenario: str,
    method: str,
    path: str,
    expected: int,
    body: object = None,
    raw: str | None = None,
) -> object:
    """Виконати запит і порівняти код відповіді з очікуваним."""
    status, payload = client.send(method, path, body, raw)
    results.append((scenario, f"{method} {path}", expected, status))
    verdict = "OK" if status == expected else f"FAIL, очікувалось {expected}"
    shown = raw if raw is not None else body
    print(f"  {method} {path}")
    if shown is not None:
        text = (
            shown
            if isinstance(shown, str)
            else json.dumps(shown, ensure_ascii=False)
        )
        print(f"    body: {text[:PREVIEW_LENGTH]}")
    print(f"    -> {status} [{verdict}] {preview(payload)}")
    return payload if status == expected else None


def skipped(reason: str) -> None:
    """Повідомити, що залежні кроки пропущено."""
    print(f"  наступні кроки пропущено: {reason}")


def title(number: int, text: str) -> None:
    """Вивести заголовок сценарію."""
    print(f"\n=== {number}. {text} ===")


def run(client: Client) -> None:
    """Пройти сценарії 2-13 із завдання 3."""
    title(2, "Сервісні маршрути")
    check(client, "2", "GET", "/ping", 200)
    check(client, "2", "GET", "/student", 200)
    check(client, "2", "GET", "/categories", 200)

    title(3, "CRUD одного запису")
    created = check(
        client, "3", "POST", "/records", 201, record("V09-CRUD", value=12.5)
    )
    if created is None:
        skipped("запис V09-CRUD не створено")
    else:
        path = f"/records/{created['id']}"
        check(client, "3", "GET", path, 200)
        check(
            client,
            "3",
            "PUT",
            path,
            200,
            record("V09-CRUD", 3, value=16.0, status="done", title="Замінено"),
        )
        check(client, "3", "DELETE", path, 204)
        check(client, "3", "GET", path, 404)

    title(4, "Фільтри, limit і offset")
    check(client, "4", "GET", "/records?category_id=1", 200)
    check(client, "4", "GET", "/records?category_id=2&status=new", 200)
    check(client, "4", "GET", "/records?min_value=15", 200)
    check(client, "4", "GET", "/records?limit=3&offset=0", 200)
    check(client, "4", "GET", "/records?limit=3&offset=3", 200)
    check(client, "4", "GET", "/records?category_id=99", 200)

    title(5, "Некоректні дані (422)")
    before = len(client.all_codes())
    check(client, "5", "POST", "/records", 422, record("V09-NEG", value=-1))
    check(client, "5", "POST", "/records", 422, record("V09-EMP", title="   "))
    check(
        client, "5", "POST", "/records", 422, record("V09-ST", status="closed")
    )
    check(client, "5", "GET", "/records?limit=0", 422)
    print(f"  записів до: {before}, після: {len(client.all_codes())}")

    title(6, "Неправильний тип і нескінченність (422)")
    check(client, "6", "POST", "/records", 422, record("V09-T", value="abc"))
    check(
        client,
        "6",
        "POST",
        "/records",
        422,
        raw=json.dumps(record("V09-INF"), ensure_ascii=False).replace(
            "10.0", "1e309"
        ),
    )
    check(client, "6", "POST", "/records", 422, record("V09-X", extra="field"))

    title(7, "Неіснуючі ресурси (404)")
    check(client, "7", "GET", "/records/999999", 404)
    check(client, "7", "POST", "/records", 404, record("V09-NOCAT", 999))

    title(8, "Повторний code і назва категорії (409)")
    check(client, "8", "POST", "/records", 409, record("V09-01", 2))
    check(client, "8", "POST", "/categories", 409, {"name": "siem"})
    check(client, "8", "GET", "/records/1", 200)

    title(9, "Видалення категорій")
    check(client, "9", "DELETE", "/categories/1", 409)
    empty = check(client, "9", "POST", "/categories", 201, {"name": "edr"})
    if empty is None:
        skipped("категорію edr не створено")
    else:
        check(client, "9", "DELETE", f"/categories/{empty['id']}", 204)
    check(client, "9", "GET", "/categories", 200)

    title(10, "Коректний пакет із двох записів")
    batch = check(
        client,
        "10",
        "POST",
        "/records/bulk",
        201,
        [record("V09-B1", 1, value=14.0), record("V09-B2", 2, value=22.5)],
    )

    title(11, "Пакет з дублікатом code (409, відкат)")
    before = client.all_codes()
    check(
        client,
        "11",
        "POST",
        "/records/bulk",
        409,
        [record("V09-ROLLBACK", 1, value=4.0), record("V09-01", 2)],
    )
    after = client.all_codes()
    print(
        f"  записів до: {len(before)}, після: {len(after)}, "
        f"V09-ROLLBACK у базі: {'V09-ROLLBACK' in after}"
    )

    title(12, "Пакет з неіснуючою категорією (404, відкат)")
    before = client.all_codes()
    check(
        client,
        "12",
        "POST",
        "/records/bulk",
        404,
        [record("V09-ROLLBACK", 1, value=4.0), record("V09-NOCAT", 999)],
    )
    after = client.all_codes()
    print(
        f"  записів до: {len(before)}, після: {len(after)}, "
        f"V09-ROLLBACK у базі: {'V09-ROLLBACK' in after}"
    )

    title(13, "Спроба SQL-ін'єкції в q")
    before = len(client.all_codes())
    check(client, "13", "GET", "/records?q=%27%20OR%201%3D1%20--", 200)
    check(client, "13", "GET", "/records?q=%25", 200)
    print(f"  записів до: {before}, після: {len(client.all_codes())}")

    for item in batch or []:
        client.send("DELETE", f"/records/{item['id']}")


def main() -> int:
    """Перевірити доступність API і запустити сценарії."""
    parser = argparse.ArgumentParser(
        description="Сценарії перевірки API з завдання 3 (ЛР №3)"
    )
    parser.add_argument("--url", default=DEFAULT_URL)
    args = parser.parse_args()

    client = Client(args.url)
    try:
        client.send("GET", "/ping")
    except urllib.error.URLError:
        print(f"API недоступне за адресою {args.url}. Спочатку запустіть:")
        print("  uvicorn labs.lab03.main:app --host 127.0.0.1 --port 8000")
        return 1

    run(client)
    failed = [item for item in results if item[2] != item[3]]
    print(f"\nПеревірок: {len(results)}, неуспішних: {len(failed)}")
    for scenario, request, expected, status in failed:
        print(f"  [{scenario}] {request}: {status}, очікувалось {expected}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
