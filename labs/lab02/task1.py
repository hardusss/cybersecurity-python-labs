import hashlib
import hmac
import os
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

PBKDF2_ALGORITHM = "sha256"
PBKDF2_ITERATIONS = 600_000
SALT_SIZE = 16
SESSION_TIMEOUT_SEC = 900
EMAIL_PATTERN = re.compile(
    r"[A-Za-z][A-Za-z0-9_]{2,63}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+"
)


def utc_now() -> datetime:
    """Повернути поточний час у UTC."""
    return datetime.now(timezone.utc)


class User:
    """Користувач з email і хешем пароля."""

    def __init__(
        self,
        username: str,
        email: str,
        role: str = "user",
        active: bool = True,
        password: str | None = None,
    ) -> None:
        self.username = username
        self.email = email
        self.role = role
        self.active = active
        self.__password_hash: bytes | None = None
        self.__password_salt: bytes | None = None
        if password is not None:
            self.set_password(password)

    @property
    def email(self) -> str:
        """Email користувача з перевіркою формату."""
        return self._email

    @email.setter
    def email(self, value: str) -> None:
        if not isinstance(value, str) or not EMAIL_PATTERN.fullmatch(value):
            raise ValueError(f"некоректний email: {value!r}")
        self._email = value

    @staticmethod
    def _derive_key(password: str, salt: bytes) -> bytes:
        """Обчислити PBKDF2-хеш пароля з сіллю."""
        return hashlib.pbkdf2_hmac(
            PBKDF2_ALGORITHM, password.encode(), salt, PBKDF2_ITERATIONS
        )

    def set_password(self, password: str) -> None:
        """Згенерувати нову сіль і зберегти хеш пароля."""
        if not password:
            raise ValueError("пароль не може бути порожнім")
        self.__password_salt = os.urandom(SALT_SIZE)
        self.__password_hash = self._derive_key(password, self.__password_salt)

    def check_password(self, password: str) -> bool:
        """Перевірити пароль, порівнюючи хеші за сталий час."""
        if self.__password_hash is None or self.__password_salt is None:
            return False
        candidate = self._derive_key(password, self.__password_salt)
        return hmac.compare_digest(candidate, self.__password_hash)

    def deactivate(self) -> None:
        """Деактивувати обліковий запис."""
        self.active = False

    def __str__(self) -> str:
        state = "active" if self.active else "inactive"
        return f"{self.username} <{self.email}> role={self.role} {state}"


class Admin(User):
    """Адміністратор із набором дозволів."""

    def __init__(
        self,
        username: str,
        email: str,
        permissions: Iterable[str] = (),
        active: bool = True,
        password: str | None = None,
    ) -> None:
        super().__init__(username, email, "admin", active, password)
        self.permissions: set[str] = set(permissions)

    def grant_permission(self, permission: str) -> None:
        """Видати дозвіл."""
        self.permissions.add(permission)

    def revoke_permission(self, permission: str) -> None:
        """Відкликати дозвіл, якщо він є."""
        self.permissions.discard(permission)

    def has_permission(self, permission: str) -> bool:
        """Перевірити, чи є дозвіл."""
        return permission in self.permissions

    def __str__(self) -> str:
        granted = ", ".join(sorted(self.permissions)) or "-"
        return f"{super().__str__()} permissions=[{granted}]"


class Session:
    """Сеанс користувача з часом входу і останньої дії."""

    def __init__(self, ip: str) -> None:
        self.ip = ip
        self.login_time = utc_now()
        self.last_activity = self.login_time

    def touch(self) -> None:
        """Оновити час останньої дії."""
        self.last_activity = utc_now()

    def is_active(self, timeout_sec: int) -> bool:
        """Перевірити, чи не минув час бездіяльності."""
        if timeout_sec <= 0:
            raise ValueError("timeout_sec має бути додатним")
        idle = utc_now() - self.last_activity
        return idle <= timedelta(seconds=timeout_sec)


@dataclass(frozen=True, slots=True)
class AuditRecord:
    """Незмінний запис журналу аудиту."""

    timestamp: datetime
    username: str
    action: str

    def __str__(self) -> str:
        return (
            f"{self.timestamp:%Y-%m-%d %H:%M:%S} UTC | "
            f"{self.username:<10} | {self.action}"
        )


class AuditLog:
    """Журнал подій входу і виходу."""

    def __init__(self) -> None:
        self.records: list[AuditRecord] = []

    def add_log(self, username: str, action: str) -> AuditRecord:
        """Додати подію в журнал."""
        record = AuditRecord(utc_now(), username, action)
        self.records.append(record)
        return record

    def show_all(self) -> None:
        """Вивести всі події журналу."""
        for record in self.records:
            print(record)


class UserAccount:
    """Обліковий запис, що поєднує користувача, сеанс і журнал."""

    _FIELDS: dict[str, tuple[str, type]] = {
        "user": ("username", str),
        "email": ("email", str),
        "role": ("role", str),
        "active": ("active", bool),
    }

    def __init__(self, user: User, audit: AuditLog | None = None) -> None:
        self.user = user
        self.audit = audit if audit is not None else AuditLog()
        self.session: Session | None = None

    def login(self, username: str, password: str, ip: str) -> bool:
        """Перевірити дані і створити сеанс після успішного входу."""
        if (
            username != self.user.username
            or not self.user.active
            or not self.user.check_password(password)
        ):
            self.audit.add_log(username, "login_failure")
            return False
        self.session = Session(ip)
        self.session.touch()
        self.audit.add_log(username, "login_success")
        return True

    def is_authenticated(self) -> bool:
        """Перевірити сеанс, не подовжуючи його."""
        if self.session is None:
            return False
        if self.session.is_active(SESSION_TIMEOUT_SEC):
            return True
        self.session = None
        self.audit.add_log(self.user.username, "session_timeout")
        return False

    def logout(self) -> None:
        """Завершити сеанс."""
        if self.session is None:
            return
        self.session = None
        self.audit.add_log(self.user.username, "logout")

    def __getitem__(self, key: str) -> object:
        """Повернути значення дозволеного поля."""
        attribute, _ = self._field(key)
        return getattr(self.user, attribute)

    def __setitem__(self, key: str, value: object) -> None:
        """Змінити дозволене поле з перевіркою типу."""
        attribute, expected = self._field(key)
        if not isinstance(value, expected):
            raise TypeError(
                f"{key!r} очікує {expected.__name__}, "
                f"отримано {type(value).__name__}"
            )
        setattr(self.user, attribute, value)

    @classmethod
    def _field(cls, key: str) -> tuple[str, type]:
        try:
            return cls._FIELDS[key]
        except KeyError:
            raise KeyError(f"недозволений ключ: {key!r}") from None
