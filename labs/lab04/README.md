# Лабораторна робота №4

Перегляд запису про вразливість у NVD і правило варіанта для CVSS v3.1.

Варіант 9: відбір вразливостей з **локальним вектором атаки** для ручного
огляду. Запис отримує `review`, якщо в одній і тій самій вибраній оцінці
CVSS v3.1 `baseScore >= 5.0` і `attackVector == "LOCAL"`.

## Встановлення

Python 3.12 або новіший. Команди виконуються з кореня репозиторію.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Запуск

Локальний режим, без мережі:

```bash
python -m labs.lab04.main --cve CVE-2099-10001 --input labs/lab04/data/nvd_sample.json
```

Один запит до NVD CVE API 2.0:

```bash
python -m labs.lab04.main --cve CVE-2021-44228
```

Ключ API необов'язковий. Якщо змінна середовища `NVD_API_KEY` непорожня,
ключ передається в заголовку `apiKey`, а не в URL:

```bash
export NVD_API_KEY="..."
```

Ключ не зберігається у файлах проєкту і не виводиться програмою.

## Формат звіту

У stdout виводиться один JSON-об'єкт з ключами `cve_id`, `variant`,
`description`, `vuln_status`, `cvss_version`, `score`, `score_source`,
`vector`, `rule`, `observed`, `decision`. Значення `decision`:

| Стан | Умова |
|---|---|
| `not_found` | пошук не повернув запису |
| `rejected` | `vulnStatus` дорівнює `Rejected` |
| `insufficient_data` | немає статусу, оцінки v3.1 або поля `attackVector` |
| `review` | `baseScore >= 5.0` і `attackVector == "LOCAL"` |
| `other` | даних достатньо, але умова не виконується |

## Коди завершення

- `0` - звіт сформовано, зокрема `not_found` і `insufficient_data`;
- `1` - помилка мережі, HTTP, читання файла, JSON або структури даних;
- `2` - неправильні аргументи або `VARIANT_NUMBER`.

Повідомлення про помилки виводяться у stderr без трасування.

## Тести і стиль

```bash
python -m pytest labs/lab04/tests -q
ruff check labs/lab04
ruff format --check labs/lab04
```

`tests/conftest.py` перед кожним тестом видаляє `NVD_API_KEY` і забороняє
справжні запити Requests, тому тести не звертаються до мережі.
