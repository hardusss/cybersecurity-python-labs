import sys

APP_TITLE = "Облік часу опрацювання повідомлень"
APP_DESCRIPTION = (
    "Навчальний сервіс обліку тривалості перевірки повідомлень про події "
    "безпеки (ЛР №3, варіант 9). Категорія визначає джерело повідомлення "
    "(siem, helpdesk, monitoring), `value` - тривалість опрацювання у "
    "хвилинах, `status` - стан перевірки вимірювання. Поріг реагування "
    "15 хвилин: записи з `value >= 15` можна вибрати фільтром "
    "`min_value=15`."
)
APP_VERSION = "1.0.0"

UNIT = "minutes"
THRESHOLD = 15.0
VALUE_MIN = 0.0
VALUE_MAX = sys.float_info.max
MAX_ID = 2**63 - 1

DEFAULT_LIMIT = 20
MAX_LIMIT = 100
MAX_BATCH_SIZE = 100
