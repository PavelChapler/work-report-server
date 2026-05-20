"""Проверка формулировок без нейросети — по списку «нежелательных» слов.

Текст НЕ меняется автоматически: только предупреждения и предложения
более формальных замен. Применение замен — будущая ручная кнопка.
"""
import re

from .base import ReportReviewer, ReviewResult, Suggestion

# фраза -> (предупреждение, формальная замена)
_RULES: list[tuple[str, str, str]] = [
    ("ничего не делал", "Простой по организационным причинам",
     "Формулировка «ничего не делал» недопустима в отчёте"),
    ("искал работу", "Анализ задач / подготовка к работе",
     "Формулировка «искал работу» недопустима в отчёте"),
    ("тупил", "Анализ задачи / разбор требований",
     "Разговорное «тупил» лучше заменить на нейтральное"),
    ("ждал", "Ожидание ответа / зависимость от смежной задачи",
     "«ждал» стоит уточнить: ожидание чего именно"),
]


class RuleBasedReviewer(ReportReviewer):
    def review(self, text: str) -> ReviewResult:
        res = ReviewResult()
        low = text.lower()
        for phrase, replacement, reason in _RULES:
            if re.search(r"\b" + re.escape(phrase), low):
                res.warnings.append(f"Найдена формулировка: «{phrase}».")
                res.suggestions.append(
                    Suggestion(
                        original=phrase,
                        suggestion=replacement,
                        reason=reason,
                    )
                )
        return res
