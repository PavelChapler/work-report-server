"""Загрузка конфигурации из .env. Пароли только отсюда, нигде не логируются."""
import os
from pathlib import Path

from dotenv import load_dotenv

# .env лежит в корне проекта (на уровень выше пакета app/)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def _int(value: str, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _env(*names: str, default: str = "") -> str:
    """Первая непустая из переменных окружения (ZIMBRA_* — запасной алиас)."""
    for name in names:
        val = os.getenv(name)
        if val not in (None, ""):
            return val
    return default


# --- Данные работника ---
FIO = os.getenv("REPORT_FIO", "Караваев Павел Андреевич")
POSITION = os.getenv("REPORT_POSITION", "Фронтенд-разработчик 3 категории")
DEPARTMENT = os.getenv("REPORT_DEPARTMENT", 'Центр разработки ПО "Госфинансы" (ОП №1)')

# --- SMTP (провайдеро-независимо: Gmail для теста / Zimbra в проде) ---
# Имена SMTP_* основные; ZIMBRA_* поддерживаются как запасной алиас.
SMTP_HOST = _env("SMTP_HOST", "ZIMBRA_SMTP_HOST").strip()
SMTP_PORT = _int(_env("SMTP_PORT", "ZIMBRA_SMTP_PORT", default="587"), 587)
SMTP_LOGIN = _env("SMTP_LOGIN", "ZIMBRA_LOGIN").strip()
SMTP_PASSWORD = _env("SMTP_PASSWORD", "ZIMBRA_PASSWORD")  # НИКОГДА не логировать
# Подпись сервера в интерфейсе: "Gmail" для теста, "Zimbra" в проде.
SMTP_LABEL = _env("SMTP_LABEL", default="SMTP-сервер").strip()

# --- Почта ---
# From: для Gmail должен совпадать с логином (по умолчанию = SMTP_LOGIN).
MAIL_FROM = _env("MAIL_FROM", default=SMTP_LOGIN).strip()
MAIL_TO = _env("MAIL_TO").strip()
MAIL_CC = _env("MAIL_CC").strip()
SUBJECT_TEMPLATE = _env(
    "MAIL_SUBJECT_TEMPLATE", default="Отчёт за {date} — Караваев П.А."
)

# Шаблон имени DOCX-файла. Плейсхолдер {date} -> дата в формате дд.мм.гггг.
REPORT_FILENAME_TEMPLATE = os.getenv(
    "REPORT_FILENAME_TEMPLATE",
    "Самофотография_рабочего_дня_Караваев_{date}",
)

# --- Приложение ---
APP_PASSWORD = os.getenv("APP_PASSWORD", "")
DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", "./output"))

if not DATA_DIR.is_absolute():
    DATA_DIR = (PROJECT_ROOT / DATA_DIR).resolve()
if not OUTPUT_DIR.is_absolute():
    OUTPUT_DIR = (PROJECT_ROOT / OUTPUT_DIR).resolve()

DATA_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "reports.db"

# --- Будущая локальная LLM (этап 2) ---
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1")

# Норматив полного рабочего дня
FULL_WORK_MINUTES = 8 * 60  # 08:00:00 без обеда
LUNCH_MINUTES = 60          # 01:00:00 обед
