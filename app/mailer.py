"""Отправка отчёта через Zimbra SMTP.

Zimbra доступна только при включённом отдельном VPN, поэтому перед
отправкой проверяем доступность хоста:порта. Пароль не логируется.
"""
import logging
import smtplib
import socket
import ssl
from email.message import EmailMessage
from pathlib import Path

from . import config
from .docx_generator import display_date

log = logging.getLogger("mailer")

BODY_TEMPLATE = (
    "Добрый день.\n\n"
    "Направляю отчёт за {date} во вложении.\n\n"
    "С уважением,\n"
    "Караваев Павел\n"
)


def zimbra_available(timeout: float = 5.0) -> bool:
    """TCP-проверка доступности SMTP-сервера (без логина).

    Работает с любым провайдером: Gmail для теста (доступен без VPN),
    Zimbra в проде (нужен рабочий VPN). Имя оставлено для совместимости.
    """
    if not config.SMTP_HOST:
        return False
    try:
        with socket.create_connection(
            (config.SMTP_HOST, config.SMTP_PORT), timeout=timeout
        ):
            return True
    except OSError:
        return False


def _build_message(report_date: str, docx_path: str) -> EmailMessage:
    disp = display_date(report_date)
    msg = EmailMessage()
    msg["Subject"] = config.SUBJECT_TEMPLATE.format(date=disp)
    msg["From"] = config.MAIL_FROM
    msg["To"] = config.MAIL_TO
    if config.MAIL_CC:
        msg["Cc"] = config.MAIL_CC
    msg.set_content(BODY_TEMPLATE.format(date=disp))

    path = Path(docx_path)
    with open(path, "rb") as fh:
        msg.add_attachment(
            fh.read(),
            maintype="application",
            subtype="vnd.openxmlformats-officedocument.wordprocessingml.document",
            filename=path.name,
        )
    return msg


def send_report(report_date: str, docx_path: str) -> str | None:
    """Отправляет письмо. Возвращает None при успехе или текст ошибки.

    Сетевые сбои не пробрасываются наружу — возвращается строка ошибки,
    чтобы вызывающий код проставил статус send_pending/send_error.
    """
    if not config.MAIL_TO:
        return "Не задан MAIL_TO в .env"
    if not Path(docx_path).exists():
        return f"Файл не найден: {docx_path}"

    msg = _build_message(report_date, docx_path)
    recipients = [config.MAIL_TO] + (
        [config.MAIL_CC] if config.MAIL_CC else []
    )

    try:
        if config.SMTP_PORT == 465:
            server = smtplib.SMTP_SSL(
                config.SMTP_HOST,
                config.SMTP_PORT,
                timeout=30,
                context=ssl.create_default_context(),
            )
        else:
            server = smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=30)
            server.starttls(context=ssl.create_default_context())
        with server:
            server.login(config.SMTP_LOGIN, config.SMTP_PASSWORD)
            server.send_message(msg, to_addrs=recipients)
        log.info("Отчёт за %s отправлен на %s", report_date, config.MAIL_TO)
        return None
    except (OSError, smtplib.SMTPException) as exc:
        # В сообщении нет пароля — только тип/текст сетевой ошибки.
        err = f"{type(exc).__name__}: {exc}"
        log.warning("Ошибка отправки отчёта за %s: %s", report_date, err)
        return err
