# cybersecurity-python-labs

Лабораторні роботи з Python у задачах кібербезпеки.

Студент: Клепар Данило Богданович, група КБ-203, варіант 9.

## Середовище

Python 3.12 або новіший.

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Усі команди виконуються з кореня репозиторію.

## ЛР №1. Основи Python, Git і PEP 8

```bash
python -m labs.lab01.main
python -m labs.lab01.task1
python -m labs.lab01.task2
python -m labs.lab01.task3
```

## ЛР №2. Консольні утиліти

```bash
python -m labs.lab02.main demo
python -m labs.lab02.main analyze
```

Деталі в `labs/lab02/README.md`.

## ЛР №3. FastAPI і SQLite

```bash
python -m labs.lab03.seed
uvicorn labs.lab03.main:app --reload --host 127.0.0.1 --port 8000
python -m labs.lab03.check_api
```

Деталі в `labs/lab03/README.md`.

## ЛР №4. NVD API і pytest

```bash
python -m labs.lab04.main --cve CVE-2099-10001 --input labs/lab04/data/nvd_sample.json
python -m labs.lab04.main --cve CVE-2021-44228
python -m pytest labs/lab04/tests -q
```

Деталі в `labs/lab04/README.md`.

## ЛР №5. Парсинг HTML і аналіз даних

```bash
python -m labs.lab05.main --input-dir labs/lab05/data/variant_09 --output-dir labs/lab05/results/run_09
python -m pytest labs/lab05/tests -q
```

Деталі в `labs/lab05/README.md`.

## Перевірка стилю

```bash
ruff check .
ruff format --check .
```

## Структура

```
shared/
    student.py      ПІБ, група, варіант
    console.py      вивід таблиць у консоль
labs/
    lab01/          паролі, контроль доступу, хешування
    lab02/          ООП-модель і аудитор HTTP-заголовків
    lab03/          Web API на FastAPI з базою SQLite
    lab04/          клієнт NVD API, правило CVSS, тести pytest
    lab05/          парсинг HTML, pandas, NumPy, SciPy
```
