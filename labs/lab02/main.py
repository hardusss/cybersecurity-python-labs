import argparse
import sys
from datetime import timedelta

from labs.lab02 import task2
from labs.lab02.task1 import (
    SESSION_TIMEOUT_SEC,
    Admin,
    AuditLog,
    User,
    UserAccount,
)
from shared.console import print_section, print_student


def show(label: str, value: object) -> None:
    """Вивести підпис і значення одним рядком."""
    print(f"  {label:<38} -> {value}")


def try_set(account: UserAccount, key: str, value: object) -> None:
    """Записати поле через ключ і показати результат або помилку."""
    try:
        account[key] = value
        show(f"account[{key!r}] = {value!r}", "OK")
    except (KeyError, TypeError, ValueError) as error:
        show(f"account[{key!r}] = {value!r}", f"{type(error).__name__}")
        print(f"      {error}")


def demo() -> None:
    """Показати роботу класів завдання 1."""
    print_section("Завдання 1. Модель користувача й облікового запису")
    print_student()

    audit = AuditLog()
    analyst = User(
        "oleh_soc", "oleh_soc@corp.example", "analyst", password="Siem#Watch26"
    )
    admin = Admin(
        "dan_admin",
        "dan_admin@corp.example",
        permissions=("read_logs",),
        password="Root@Vault2026",
    )
    account = UserAccount(analyst, audit)
    admin_account = UserAccount(admin, audit)
    print(f"User:  {analyst}")
    print(f"Admin: {admin}")

    print_section("Вхід у систему")
    show(
        "login з невірним паролем",
        account.login("oleh_soc", "Siem#Watch25", "10.0.0.15"),
    )
    show(
        "login з правильним паролем",
        account.login("oleh_soc", "Siem#Watch26", "10.0.0.15"),
    )
    show("is_authenticated()", account.is_authenticated())
    session = account.session
    show("сеанс", f"ip={session.ip}, login={session.login_time:%H:%M:%S} UTC")

    print_section("Зміна email з валідацією")
    try_set(account, "email", "oleh.soc@corp.example")
    try_set(account, "email", "1oleh@corp.example")
    try_set(account, "email", "oleh_soc@localhost")
    try_set(account, "email", "oleh_analyst@soc.corp.example")
    show("analyst.email", analyst.email)

    print_section("Права адміністратора")
    admin.grant_permission("manage_users")
    admin.grant_permission("rotate_keys")
    show(
        "has_permission('manage_users')", admin.has_permission("manage_users")
    )
    admin.revoke_permission("read_logs")
    show("has_permission('read_logs')", admin.has_permission("read_logs"))
    print(f"  {admin}")

    print_section("Завершення сеансу за таймаутом")
    show(
        "admin login",
        admin_account.login("dan_admin", "Root@Vault2026", "192.168.10.5"),
    )
    show("is_authenticated() одразу", admin_account.is_authenticated())
    admin_account.session.last_activity -= timedelta(
        seconds=SESSION_TIMEOUT_SEC + 1
    )
    show(
        f"через {SESSION_TIMEOUT_SEC + 1} с без дій",
        admin_account.is_authenticated(),
    )
    show("сеанс після таймауту", admin_account.session)

    print_section("Вихід і деактивація")
    account.logout()
    show("is_authenticated() після logout", account.is_authenticated())
    analyst.deactivate()
    show(
        "login неактивного користувача",
        account.login("oleh_soc", "Siem#Watch26", "10.0.0.15"),
    )

    print_section("Доступ через __getitem__ / __setitem__")
    show("account['user']", account["user"])
    show("account['active']", account["active"])
    try_set(account, "role", "senior_analyst")
    try_set(account, "active", "yes")
    try_set(account, "password_hash", "x")
    try:
        account["password_salt"]
    except KeyError as error:
        show("account['password_salt']", f"KeyError {error}")
    print(f"  {analyst}")

    print_section("Журнал AuditLog")
    audit.show_all()


def build_parser() -> argparse.ArgumentParser:
    """Створити розбір аргументів з командами demo і analyze."""
    parser = argparse.ArgumentParser(
        prog="python -m labs.lab02.main",
        description="ЛР №2, варіант 9: демонстрація ООП і аудитор "
        "HTTP-заголовків",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo", help="демонстрація класів завдання 1")
    analyze = commands.add_parser(
        "analyze", help="аудит HTTP-заголовків (завдання 2)"
    )
    task2.add_arguments(analyze)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Запустити вибрану команду і повернути код виходу."""
    args = build_parser().parse_args(argv)
    if args.command == "demo":
        demo()
        return 0
    return task2.run(args)


if __name__ == "__main__":
    sys.exit(main())
