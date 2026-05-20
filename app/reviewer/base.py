"""Базовый интерфейс проверки/улучшения формулировок отчёта.

Используется уже сейчас (RuleBasedReviewer) и будет переиспользован
будущим OllamaReviewer без изменения вызывающего кода.
"""
from dataclasses import dataclass, field


@dataclass
class Suggestion:
    original: str      # что нашли
    suggestion: str    # чем заменить
    reason: str        # почему


@dataclass
class ReviewResult:
    warnings: list[str] = field(default_factory=list)
    suggestions: list[Suggestion] = field(default_factory=list)
    improved_text: str | None = None  # заполняется только LLM-ревьюером

    @property
    def has_remarks(self) -> bool:
        return bool(self.warnings or self.suggestions)


class ReportReviewer:
    """Базовый ревьюер. Ничего не меняет в тексте автоматически."""

    def review(self, text: str) -> ReviewResult:
        return ReviewResult()
