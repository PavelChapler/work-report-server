"""FastAPI-приложение: форма, предпросмотр, генерация DOCX, очередь отправки."""
import datetime
import io
import logging
from contextlib import asynccontextmanager
from urllib.parse import quote

from fastapi import FastAPI, Form, Request
from fastapi.responses import (
    FileResponse,
    JSONResponse,
    RedirectResponse,
    StreamingResponse,
)
from fastapi.templating import Jinja2Templates

from . import config, database, docx_generator, mailer, queue_worker
from .auth import (
    AuthMiddleware,
    check_password,
    clear_auth_cookie,
    set_auth_cookie,
)
from .parser import fmt_hhmm, fmt_hms, parse
from .reviewer.rules import RuleBasedReviewer
from .validator import validate

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("app")

DOCX_MEDIA = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)
_reviewer = RuleBasedReviewer()


@asynccontextmanager
async def lifespan(app: FastAPI):
    database.init_db()
    if not config.APP_PASSWORD:
        log.warning(
            "APP_PASSWORD не задан — авторизация ОТКЛЮЧЕНА. "
            "Укажите APP_PASSWORD в .env."
        )
    queue_worker.start()
    log.info("Сервис запущен. Данные: %s", config.DB_PATH)
    yield
    queue_worker.stop()


app = FastAPI(title="Work Report Server", lifespan=lifespan)
app.add_middleware(AuthMiddleware)

templates = Jinja2Templates(directory="app/templates")
templates.env.globals.update(
    hhmm=fmt_hhmm,
    hms=fmt_hms,
    disp=docx_generator.display_date,
    status_ru=database.STATUS_RU,
)


def _today() -> str:
    return datetime.date.today().strftime("%Y-%m-%d")


def _process(raw_text: str):
    """Парсинг + валидация + проверка формулировок."""
    entries, parse_errors = parse(raw_text)
    result = validate(entries)
    result.errors = parse_errors + result.errors
    review = _reviewer.review(raw_text)
    return result, review


def _safe_name(report_date: str) -> str:
    """Имя файла для хранения в OUTPUT_DIR (с временной меткой для уникальности)."""
    stamp = datetime.datetime.now().strftime("%H%M%S")
    return f"{docx_generator.report_filename(report_date)}_{stamp}.docx"


def _download_name(report_date: str) -> str:
    """Имя файла для выдачи браузеру (без временной метки)."""
    return f"{docx_generator.report_filename(report_date)}.docx"


def _content_disposition(filename: str) -> str:
    """RFC 5987: безопасно прокидывает не-ASCII (кириллицу) в заголовок."""
    try:
        filename.encode("ascii")
        return f'attachment; filename="{filename}"'
    except UnicodeEncodeError:
        return f"attachment; filename*=UTF-8''{quote(filename, safe='')}"


# ---------- Авторизация ----------
@app.get("/login")
def login_form(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})


@app.post("/login")
def login_submit(request: Request, password: str = Form(...)):
    if check_password(password):
        resp = RedirectResponse(url="/", status_code=303)
        set_auth_cookie(resp)
        return resp
    return templates.TemplateResponse(
        "login.html",
        {"request": request, "error": "Неверный пароль"},
        status_code=401,
    )


@app.get("/logout")
def logout():
    resp = RedirectResponse(url="/login", status_code=303)
    clear_auth_cookie(resp)
    return resp


# ---------- Основные страницы ----------
@app.get("/")
def index(request: Request):
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "report_date": _today(),
            "raw_text": "",
            "smtp_ok": mailer.zimbra_available(),
            "smtp_label": config.SMTP_LABEL,
        },
    )


@app.post("/preview")
def preview(
    request: Request,
    report_date: str = Form(...),
    raw_text: str = Form(...),
):
    result, review = _process(raw_text)
    return templates.TemplateResponse(
        "preview.html",
        {
            "request": request,
            "result": result,
            "review": review,
            "report_date": report_date or _today(),
            "raw_text": raw_text,
            "display_date": docx_generator.display_date(report_date),
            "smtp_ok": mailer.zimbra_available(),
            "smtp_label": config.SMTP_LABEL,
        },
    )


@app.post("/generate")
def generate(
    request: Request,
    report_date: str = Form(...),
    raw_text: str = Form(...),
):
    result, review = _process(raw_text)
    if not result.can_generate:
        return templates.TemplateResponse(
            "preview.html",
            {
                "request": request,
                "result": result,
                "review": review,
                "report_date": report_date,
                "raw_text": raw_text,
                "display_date": docx_generator.display_date(report_date),
                "smtp_ok": mailer.zimbra_available(),
            "smtp_label": config.SMTP_LABEL,
            },
            status_code=400,
        )

    doc = docx_generator.build_document(report_date, result)
    data = docx_generator.to_bytes(doc)
    filename = _download_name(report_date)
    return StreamingResponse(
        io.BytesIO(data),
        media_type=DOCX_MEDIA,
        headers={"Content-Disposition": _content_disposition(filename)},
    )


@app.post("/queue-send")
def queue_send(
    request: Request,
    report_date: str = Form(...),
    raw_text: str = Form(...),
):
    result, review = _process(raw_text)
    if not result.can_generate:
        return templates.TemplateResponse(
            "preview.html",
            {
                "request": request,
                "result": result,
                "review": review,
                "report_date": report_date,
                "raw_text": raw_text,
                "display_date": docx_generator.display_date(report_date),
                "smtp_ok": mailer.zimbra_available(),
            "smtp_label": config.SMTP_LABEL,
            },
            status_code=400,
        )

    doc = docx_generator.build_document(report_date, result)
    path = config.OUTPUT_DIR / _safe_name(report_date)
    docx_generator.save(doc, path)

    report_id = database.create_report(
        report_date=report_date,
        raw_text=raw_text,
        docx_path=str(path),
        status=database.SEND_PENDING,
    )

    # Best-effort немедленная отправка, если Zimbra уже доступна.
    if mailer.zimbra_available():
        err = mailer.send_report(report_date, str(path))
        if err:
            database.set_status(
                report_id, database.SEND_ERROR, last_error=err
            )
        else:
            database.set_status(
                report_id,
                database.SENT,
                sent_at=database.now_iso(),
                last_error=None,
            )

    return RedirectResponse(url="/history", status_code=303)


@app.post("/retry-send/{report_id}")
def retry_send(report_id: int):
    row = database.get_report(report_id)
    if row is None:
        return JSONResponse({"error": "not found"}, status_code=404)

    if mailer.zimbra_available():
        err = mailer.send_report(row["report_date"], row["docx_path"])
        if err:
            database.set_status(
                report_id, database.SEND_ERROR, last_error=err
            )
        else:
            database.set_status(
                report_id,
                database.SENT,
                sent_at=database.now_iso(),
                last_error=None,
            )
    else:
        # Zimbra недоступна — вернуть в очередь, воркер дошлёт сам.
        database.set_status(
            report_id,
            database.SEND_PENDING,
            last_error="Zimbra недоступна, ждём VPN",
        )

    return RedirectResponse(url="/history", status_code=303)


@app.get("/history")
def history(request: Request):
    return templates.TemplateResponse(
        "history.html",
        {
            "request": request,
            "reports": database.list_reports(),
            "smtp_ok": mailer.zimbra_available(),
            "smtp_label": config.SMTP_LABEL,
        },
    )


@app.get("/download/{report_id}")
def download(report_id: int):
    row = database.get_report(report_id)
    if row is None or not row["docx_path"]:
        return JSONResponse({"error": "not found"}, status_code=404)
    return FileResponse(
        row["docx_path"],
        media_type=DOCX_MEDIA,
        filename=_download_name(row["report_date"]),
    )


# ---------- Служебные ----------
@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/zimbra-status")
def zimbra_status():
    return {
        "available": mailer.zimbra_available(),
        "label": config.SMTP_LABEL,
        "host": config.SMTP_HOST,
        "port": config.SMTP_PORT,
    }
