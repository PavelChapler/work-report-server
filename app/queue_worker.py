"""Фоновый воркер очереди отправки.

Каждые 2 минуты:
  - берёт отчёты в статусе send_pending;
  - проверяет доступность Zimbra SMTP;
  - если доступна — отправляет; успех -> sent, ошибка -> send_error;
  - если недоступна — оставляет send_pending (ждёт VPN).

Отчёты в статусе send_error автоматически НЕ переотправляются —
для них есть кнопка «Повторить отправку».
"""
import logging
import threading

from . import database, mailer

log = logging.getLogger("worker")

INTERVAL_SECONDS = 120

_stop = threading.Event()
_thread: threading.Thread | None = None


def process_pending() -> None:
    pending = database.get_pending()
    if not pending:
        return

    if not mailer.zimbra_available():
        log.info("Zimbra недоступна — %d писем ждут VPN", len(pending))
        return

    for row in pending:
        err = mailer.send_report(row["report_date"], row["docx_path"])
        if err:
            database.set_status(
                row["id"], database.SEND_ERROR, last_error=err
            )
        else:
            database.set_status(
                row["id"],
                database.SENT,
                sent_at=database.now_iso(),
                last_error=None,
            )


def _loop() -> None:
    log.info("Воркер очереди запущен (интервал %d c)", INTERVAL_SECONDS)
    while not _stop.is_set():
        try:
            process_pending()
        except Exception:  # воркер не должен падать
            log.exception("Ошибка в цикле воркера")
        _stop.wait(INTERVAL_SECONDS)


def start() -> None:
    global _thread
    if _thread and _thread.is_alive():
        return
    _stop.clear()
    _thread = threading.Thread(target=_loop, name="queue-worker", daemon=True)
    _thread.start()


def stop() -> None:
    _stop.set()
