"""Заглушка под будущий локальный LLM-ревьюер через Ollama / LM Studio.

ЭТАП 2. Сейчас не используется. Когда понадобится — реализовать
review(): POST на {OLLAMA_BASE_URL}/api/generate с локальной моделью,
вернуть улучшенный текст и список изменений. Внешние сервисы запрещены —
только локальный Ollama на 127.0.0.1.
"""
from .base import ReportReviewer, ReviewResult


class OllamaReviewer(ReportReviewer):
    def __init__(self, base_url: str, model: str):
        self.base_url = base_url
        self.model = model

    def review(self, text: str) -> ReviewResult:
        # TODO (этап 2): локальный запрос к Ollama, разбор ответа,
        # заполнение improved_text и suggestions.
        raise NotImplementedError(
            "OllamaReviewer будет реализован на этапе 2"
        )
