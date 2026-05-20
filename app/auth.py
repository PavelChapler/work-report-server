"""Простая авторизация по одному паролю APP_PASSWORD.

Cookie-сессия без серверного состояния: значение cookie — это
HMAC(APP_PASSWORD, константа). Проверяется на каждый запрос
в constant-time. Пароль никуда не логируется.
"""
import hashlib
import hmac
import logging

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import RedirectResponse

from . import config

log = logging.getLogger("auth")

COOKIE_NAME = "wr_auth"
_MSG = b"work-report-auth-v1"

# Пути, не требующие авторизации.
_PUBLIC = {"/health", "/login", "/favicon.ico"}


def _token() -> str:
    return hmac.new(
        config.APP_PASSWORD.encode("utf-8"), _MSG, hashlib.sha256
    ).hexdigest()


def check_password(password: str) -> bool:
    return hmac.compare_digest(password, config.APP_PASSWORD)


def is_authenticated(request: Request) -> bool:
    if not config.APP_PASSWORD:
        return True  # авторизация отключена (см. предупреждение в main)
    cookie = request.cookies.get(COOKIE_NAME, "")
    return hmac.compare_digest(cookie, _token())


def set_auth_cookie(response) -> None:
    response.set_cookie(
        COOKIE_NAME,
        _token(),
        httponly=True,
        samesite="lax",
        max_age=60 * 60 * 24 * 30,  # 30 дней
    )


def clear_auth_cookie(response) -> None:
    response.delete_cookie(COOKIE_NAME)


class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if path in _PUBLIC or is_authenticated(request):
            return await call_next(request)
        # Неавторизован — отправляем на страницу входа.
        return RedirectResponse(url="/login", status_code=303)
