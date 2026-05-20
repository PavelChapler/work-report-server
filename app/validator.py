"""Проверка распарсенных интервалов времени.

Ошибки (errors) блокируют генерацию DOCX:
  - конец не больше начала;
  - пересечение интервалов.

Предупреждения (warnings) НЕ блокируют, но показываются:
  - пробелы между интервалами;
  - рабочее время не 08:00:00;
  - обед не найден / не 01:00:00;
  - периоды идут не по порядку;
  - слишком много строк (возможен выход на 2 страницы).
"""
from dataclasses import dataclass, field

from . import config
from .parser import Entry, fmt_hhmm, fmt_hms


@dataclass
class ValidationResult:
    entries: list[Entry]                       # в порядке возрастания начала
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    work_minutes: int = 0      # рабочее время без обеда
    lunch_minutes: int = 0     # длительность обеда
    span_minutes: int = 0      # от первого начала до последнего конца
    overtime_minutes: int = 0  # переработка сверх 8 часов

    work_start: int | None = None
    work_end: int | None = None
    lunch_start: int | None = None
    lunch_end: int | None = None

    @property
    def can_generate(self) -> bool:
        return not self.errors


def validate(entries: list[Entry]) -> ValidationResult:
    res = ValidationResult(entries=list(entries))

    if not entries:
        res.errors.append("Нет ни одной корректной строки отчёта.")
        return res

    # конец строго больше начала
    for e in entries:
        if e.end_min <= e.start_min:
            res.errors.append(
                f"Строка {e.line_no}: окончание ({fmt_hhmm(e.end_min)}) "
                f"не больше начала ({fmt_hhmm(e.start_min)})."
            )

    # порядок следования
    ordered = sorted(entries, key=lambda x: (x.start_min, x.end_min))
    if [id(x) for x in ordered] != [id(x) for x in entries]:
        res.warnings.append(
            "Периоды идут не по порядку — для проверки они отсортированы по времени."
        )
    res.entries = ordered

    # пересечения (блокируют) и пробелы (предупреждение)
    for prev, cur in zip(ordered, ordered[1:]):
        if cur.start_min < prev.end_min:
            res.errors.append(
                f"Пересечение: «{prev.desc}» ({fmt_hhmm(prev.start_min)}–"
                f"{fmt_hhmm(prev.end_min)}) и «{cur.desc}» "
                f"({fmt_hhmm(cur.start_min)}–{fmt_hhmm(cur.end_min)})."
            )
        elif cur.start_min > prev.end_min:
            gap = cur.start_min - prev.end_min
            res.warnings.append(
                f"Пробел {fmt_hms(gap)} между {fmt_hhmm(prev.end_min)} и "
                f"{fmt_hhmm(cur.start_min)} (после «{prev.desc}»)."
            )

    # обед / рабочее время
    lunch_entries = [e for e in ordered if e.is_lunch]
    res.lunch_minutes = sum(e.duration_min for e in lunch_entries)
    res.work_minutes = sum(e.duration_min for e in ordered if not e.is_lunch)

    if lunch_entries:
        res.lunch_start = lunch_entries[0].start_min
        res.lunch_end = lunch_entries[-1].end_min

    res.work_start = ordered[0].start_min
    res.work_end = ordered[-1].end_min
    res.span_minutes = res.work_end - res.work_start
    res.overtime_minutes = max(0, res.work_minutes - config.FULL_WORK_MINUTES)

    if not lunch_entries:
        res.warnings.append(
            "Обед не найден (нет строки со словом «обед»)."
        )
    elif res.lunch_minutes != config.LUNCH_MINUTES:
        res.warnings.append(
            f"Обед {fmt_hms(res.lunch_minutes)}, ожидается 01:00:00."
        )

    if res.work_minutes != config.FULL_WORK_MINUTES:
        res.warnings.append(
            f"Рабочее время без обеда {fmt_hms(res.work_minutes)}, "
            f"ожидается 08:00:00."
        )

    if len(ordered) > 14:
        res.warnings.append(
            f"Много строк ({len(ordered)}) — документ может занять 2 страницы."
        )

    return res
