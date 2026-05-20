"""Парсер строк отчёта вида: ``09:00-10:30 - описание``.

Поддерживает разные тире (-, –, —, − и т.п.) и лишние пробелы вокруг них.
Непонятные непустые строки НЕ игнорируются молча — возвращается ошибка
с номером строки.
"""
import re
from dataclasses import dataclass

# Класс символов-«тире»: дефис, неразрывный дефис, фигурное тире,
# en/em dash, минус.
_DASH = r"[-‐‑‒–—―−]"

# 09:00 - 10:30 - описание   (второе тире-разделитель необязательно)
_LINE_RE = re.compile(
    r"^\s*(\d{1,2})\s*:\s*(\d{2})"        # начало HH:MM
    r"\s*" + _DASH + r"\s*"               # тире диапазона
    r"(\d{1,2})\s*:\s*(\d{2})"            # конец HH:MM
    r"\s*(?:" + _DASH + r"\s*)?"          # необязательное тире-разделитель
    r"(.*\S)\s*$"                          # описание (минимум 1 непробельный)
)


@dataclass
class Entry:
    line_no: int          # номер строки в исходном тексте (с 1)
    raw: str              # исходная строка
    start_min: int        # минуты от начала суток
    end_min: int
    desc: str             # описание деятельности

    @property
    def duration_min(self) -> int:
        return self.end_min - self.start_min

    @property
    def is_lunch(self) -> bool:
        return "обед" in self.desc.lower()


def fmt_hhmm(minutes: int) -> str:
    """Минуты от начала суток -> ``HH:MM``."""
    minutes = int(minutes)
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def fmt_hms(minutes: int) -> str:
    """Длительность в минутах -> ``HH:MM:SS`` (секунды всегда 00)."""
    minutes = int(minutes)
    sign = "-" if minutes < 0 else ""
    minutes = abs(minutes)
    return f"{sign}{minutes // 60:02d}:{minutes % 60:02d}:00"


def parse(text: str) -> tuple[list[Entry], list[str]]:
    """Разбирает текст отчёта.

    Возвращает (entries, errors). Пустые строки пропускаются.
    Каждая нераспознанная строка даёт сообщение об ошибке с номером строки.
    """
    entries: list[Entry] = []
    errors: list[str] = []

    for i, raw in enumerate(text.splitlines(), start=1):
        if not raw.strip():
            continue

        m = _LINE_RE.match(raw)
        if not m:
            errors.append(
                f"Строка {i}: не удалось разобрать «{raw.strip()}». "
                f"Ожидается формат: 09:00-10:30 - описание"
            )
            continue

        sh, sm, eh, em, desc = m.groups()
        sh, sm, eh, em = int(sh), int(sm), int(eh), int(em)

        if not (0 <= sh <= 23 and 0 <= eh <= 23 and 0 <= sm <= 59 and 0 <= em <= 59):
            errors.append(
                f"Строка {i}: некорректное время «{raw.strip()}» "
                f"(часы 0–23, минуты 0–59)"
            )
            continue

        entries.append(
            Entry(
                line_no=i,
                raw=raw.strip(),
                start_min=sh * 60 + sm,
                end_min=eh * 60 + em,
                desc=desc.strip(),
            )
        )

    return entries, errors
