from collections import Counter

from shared.console import print_section, print_student, print_table

users = {
    "cloud_architect": {
        "role": "cloud_security",
        "clearance": 4,
        "department": "Cloud",
        "active": True,
    },
    "devops_engineer": {
        "role": "devops",
        "clearance": 3,
        "department": "DevOps",
        "active": True,
    },
    "qa_tester": {
        "role": "quality_assurance",
        "clearance": 2,
        "department": "QA",
        "active": True,
    },
    "partner_access": {
        "role": "partner",
        "clearance": 2,
        "department": "Partnership",
        "active": True,
    },
    "migrated_user": {
        "role": "migrated",
        "clearance": 1,
        "department": "Migration",
        "active": False,
    },
}
resources = [
    ("cloud_configs", 4),
    ("deployment_pipelines", 3),
    ("test_environments", 2),
    ("partner_apis", 2),
    ("infrastructure_code", 4),
    ("shared_resources", 1),
    ("container_registry", 3),
    ("secrets_vault", 4),
    ("build_artifacts", 2),
    ("public_endpoints", 1),
]
security_levels = (
    "Development",
    "Staging",
    "Production",
    "Critical Infrastructure",
)
blocked_users = {"migrated_user", "container_breach", "pipeline_compromise"}


def level_name(level: int) -> str:
    """Повернути назву рівня безпеки за його номером."""
    return security_levels[level - 1]


def deny_reason(username: str, level: int) -> str | None:
    """Повернути причину відмови або None, якщо доступ дозволено."""
    user = users.get(username)
    if user is None:
        return "User not found"
    if username in blocked_users:
        return "User is blocked"
    if not user["active"]:
        return "Account inactive"
    if user["clearance"] >= level:
        return None
    return "Insufficient clearance"


def format_decision(username: str, resource: str, reason: str | None) -> str:
    """Сформувати рядок з рішенням про доступ."""
    verdict = "ALLOW" if reason is None else f"DENY ({reason})"
    return f"user={username} resource={resource} -> {verdict}"


def main() -> None:
    """Перевірити доступ усіх користувачів до всіх ресурсів."""
    print_section("Завдання 2. Багаторівнева система контролю доступу")
    print_student()

    print("\nРесурси системи:")
    print_table(
        ("Ресурс", "Рівень", "Назва рівня"),
        [(name, level, level_name(level)) for name, level in resources],
    )

    candidates = [*users, *sorted(blocked_users - users.keys())]
    allowed = Counter()
    print("\nПеревірка доступу:")
    for username in candidates:
        for resource, level in resources:
            reason = deny_reason(username, level)
            allowed[username] += reason is None
            print(format_decision(username, resource, reason))
        print()

    print("Підсумок:")
    print_table(
        ("Користувач", "Допуск", "Дозволено"),
        [
            (
                username,
                users.get(username, {}).get("clearance", "-"),
                f"{allowed[username]}/{len(resources)}",
            )
            for username in candidates
        ],
    )


if __name__ == "__main__":
    main()
