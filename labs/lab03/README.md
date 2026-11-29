# Лабораторна робота №3

Варіант 9: облік часу опрацювання повідомлень.

Студент: Клепар Данило Богданович, група КБ-203.

## Предметна область

Сервіс зберігає вимірювання того, скільки хвилин зайняла перевірка
повідомлення про подію безпеки.

| Поле | Значення |
|---|---|
| категорія | джерело повідомлення: `siem`, `helpdesk`, `monitoring` |
| `value` | тривалість опрацювання, хвилини (`float`, не менше 0, скінченне) |
| `status` | стан перевірки вимірювання: `new`, `in_progress`, `done` |
| поріг | 15 хвилин, записи з `value >= 15` дає фільтр `min_value=15` |

## Встановлення

Python 3.10 або новіший. З кореня репозиторію:

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Структура

```
labs/lab03/
    main.py          FastAPI-застосунок, /ping, /student, обробники помилок
    database.py      підключення і виконання schema.sql
    schema.sql       готова схема (блок для варіантів 7-9)
    repository.py    параметризовані SQL-запити і транзакції
    schemas.py       Pydantic-моделі запитів і відповідей
    config.py        одиниця вимірювання, поріг, обмеження
    seed.py          початкове заповнення з data/seed.json
    check_api.py     сценарії перевірки із завдання 3
    routers/
        categories.py
        records.py
    data/
        seed.json    3 категорії і 8 записів варіанта
        lab3.sqlite3 створюється програмою, у Git не додається
```

## Запуск

```bash
python -m labs.lab03.database
python -m labs.lab03.seed
uvicorn labs.lab03.main:app --reload --host 127.0.0.1 --port 8000
```

Документація: http://127.0.0.1:8000/docs і http://127.0.0.1:8000/openapi.json

Повторний `seed` нічого не змінює, якщо в базі вже є дані.
Щоб почати з чистої бази, видаліть `labs/lab03/data/lab3.sqlite3`.

## Приклади запитів

```bash
curl -i "http://127.0.0.1:8000/ping"
curl -i "http://127.0.0.1:8000/student"
curl -i "http://127.0.0.1:8000/records?category_id=1&status=new&limit=5&offset=0"
curl -i "http://127.0.0.1:8000/records?min_value=15"

curl -i -X POST "http://127.0.0.1:8000/records" \
  -H "Content-Type: application/json" \
  -d '{"code":"V09-TEST","title":"Навчальне вимірювання","category_id":1,"value":12.5,"status":"new"}'

curl -i -X PUT "http://127.0.0.1:8000/records/9" \
  -H "Content-Type: application/json" \
  -d '{"code":"V09-TEST","title":"Оновлене вимірювання","category_id":3,"value":16.0,"status":"done"}'

curl -i -X DELETE "http://127.0.0.1:8000/records/9"

curl -i -X POST "http://127.0.0.1:8000/records/bulk" \
  -H "Content-Type: application/json" \
  -d '[{"code":"V09-ROLLBACK","title":"Перший елемент","category_id":1,"value":4.0,"status":"new"},{"code":"V09-01","title":"Дублікат коду","category_id":2,"value":5.0,"status":"new"}]'
```

Останній запит повертає `409`, а `V09-ROLLBACK` у базі не з'являється.

## Сценарії перевірки

При запущеному сервері в іншому терміналі:

```bash
python -m labs.lab03.check_api
```

Скрипт проходить сценарії 2-13 із завдання 3, порівнює коди відповідей
з очікуваними і в кінці прибирає створені ним записи.
Сценарій 14 (перезапуск): створіть запис через `POST /records`,
зупиніть uvicorn (Ctrl+C), запустіть знову і виконайте `GET /records/{id}`.

## Коди відповідей

| Код | Коли |
|---|---|
| 200 | успішне читання або заміна |
| 201 | створення категорії, запису або пакета |
| 204 | видалення, тіло порожнє |
| 404 | немає запису або категорії |
| 409 | дублікат `code` чи назви категорії, видалення непорожньої категорії |
| 422 | дані не відповідають моделі або обмеженням параметрів |
| 500 | неочікувана помилка бази, деталі тільки в лозі сервера |
