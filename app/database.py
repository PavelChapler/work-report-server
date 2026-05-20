"""SQLite-хранилище отчётов и очереди отправки.

Соединение открывается на каждую операцию — это безопасно при работе
из веб-обработчиков и из фонового потока одновременно.
"""
import datetime
import sqlite3

from . import config

# Статусы отчёта
DRAFT = "draft"
GENERATED = "generated"
SEND_PENDING = "send_pending"
SENT = "sent"
SEND_ERROR = "send_error"

STATUS_RU = {
    DRAFT: "черновик",
    GENERATED: "DOCX сформирован",
    SEND_PENDING: "ждёт доступности SMTP / VPN",
    SENT: "отправлен",
    SEND_ERROR: "ошибка отправки",
}


def now_iso() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(config.DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _conn() as c:
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS reports (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                report_date TEXT NOT NULL,
                raw_text    TEXT NOT NULL,
                docx_path   TEXT,
                status      TEXT NOT NULL,
                created_at  TEXT NOT NULL,
                sent_at     TEXT,
                last_error  TEXT
            )
            """
        )


def create_report(report_date: str, raw_text: str, docx_path: str, status: str) -> int:
    with _conn() as c:
        cur = c.execute(
            """
            INSERT INTO reports
                (report_date, raw_text, docx_path, status, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (report_date, raw_text, docx_path, status, now_iso()),
        )
        return cur.lastrowid


def get_report(report_id: int) -> sqlite3.Row | None:
    with _conn() as c:
        return c.execute(
            "SELECT * FROM reports WHERE id = ?", (report_id,)
        ).fetchone()


def list_reports() -> list[sqlite3.Row]:
    with _conn() as c:
        return c.execute(
            "SELECT * FROM reports ORDER BY id DESC"
        ).fetchall()


def get_pending() -> list[sqlite3.Row]:
    """Отчёты, ожидающие автоматической отправки фоновым воркером."""
    with _conn() as c:
        return c.execute(
            "SELECT * FROM reports WHERE status = ? ORDER BY id",
            (SEND_PENDING,),
        ).fetchall()


def set_status(
    report_id: int,
    status: str,
    *,
    sent_at: str | None = None,
    last_error: str | None = None,
) -> None:
    with _conn() as c:
        c.execute(
            """
            UPDATE reports
               SET status = ?,
                   sent_at = COALESCE(?, sent_at),
                   last_error = ?
             WHERE id = ?
            """,
            (status, sent_at, last_error, report_id),
        )
