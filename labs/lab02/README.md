# Лабораторна робота №2

Варіант 9: аудитор безпеки HTTP-заголовків відповідей.

Студент: Клепар Данило Богданович, група КБ-203.

## Встановлення

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Усі команди виконуються з кореня репозиторію.

## Структура

```
labs/lab02/
    main.py         команди demo та analyze
    task1.py        класи User, Admin, Session, AuditLog, UserAccount
    task2.py        аудитор HTTP-заголовків
    data/
        data_v09/
            headers.json    вхідні дані варіанта з lab2_data.zip
```

`headers.json` - масив об'єктів `{"url": ..., "headers": {...}}`.

## Завдання 1

```bash
python -m labs.lab02.main demo
```

## Завдання 2

```bash
python -m labs.lab02.main analyze
python -m labs.lab02.main analyze \
    --headers-file labs/lab02/data/data_v09/headers.json \
    --output-csv labs/lab02/data/headers_audit.csv \
    --log-level INFO
python -m labs.lab02.main analyze --strict --log-level WARNING
```

Утиліту можна запускати і напряму: `python -m labs.lab02.task2 --help`.

| Параметр | Типово | Опис |
|---|---|---|
| `--headers-file` | `labs/lab02/data/data_v09/headers.json` | JSON із заголовками відповідей |
| `--output-csv` | `labs/lab02/data/headers_audit.csv` | файл з результатами аудиту |
| `--strict` | вимкнено | будь-яке зауваження дає статус FAIL |
| `--log-level` | `INFO` | DEBUG, INFO, WARNING або ERROR |

## Як рахується оцінка

Старт - 100 балів. Відсутній заголовок знімає його вагу:
HSTS 25, CSP 25, X-Frame-Options 15, X-Content-Type-Options 15.
Заголовок зі слабким значенням (HSTS `max-age` менше року,
CSP без `default-src` або з `'unsafe-inline'` чи `'unsafe-eval'`) знімає
половину ваги. Версія у `Server` (регулярний вираз `назва/1.2.3`) і будь-яке
значення `X-Powered-By` (з версією чи без) знімають ще по 10.

Оцінки: A+ від 95, A від 85, B від 70, C від 55, D від 40, нижче F.
Статус: FAIL нижче 50 балів, WARN якщо щось відсутнє або слабке,
інакше PASS. З `--strict` статус FAIL отримує будь-який ресурс
з зауваженнями.

## Коди виходу та помилки

| Код | Ситуація |
|---|---|
| 0 | аудит виконано |
| 1 | `--strict` і є хоча б один FAIL |
| 2 | файл не знайдено, некоректний JSON або структура, помилка запису CSV |

Неправильні аргументи (наприклад `--log-level LOUD`) відхиляє `argparse`
з кодом 2 і підказкою.
