"""Генерация DOCX «Самофотография рабочего дня».

Документ строится программно через python-docx, чтобы не зависеть от
бинарного шаблона. Если в templates_docx/report_template.docx позже
появится docxtpl-шаблон, сюда можно добавить ветку с docxtpl —
интерфейс функций менять не придётся.
"""
import datetime
import io

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

from . import config
from .parser import fmt_hhmm, fmt_hms
from .validator import ValidationResult

TABLE_FONT_PT = 8.5  # шрифт основной таблицы, чтобы влезть на 1 страницу


def display_date(report_date: str) -> str:
    """``2026-05-19`` -> ``19.05.2026``. Если формат иной — вернуть как есть."""
    try:
        return datetime.datetime.strptime(report_date, "%Y-%m-%d").strftime("%d.%m.%Y")
    except ValueError:
        return report_date


def _set_cell(cell, text: str, *, bold: bool = False, size: float = TABLE_FONT_PT):
    cell.text = ""
    p = cell.paragraphs[0]
    run = p.add_run(text)
    run.bold = bold
    run.font.size = Pt(size)
    run.font.name = "Times New Roman"


def build_document(report_date: str, res: ValidationResult) -> Document:
    doc = Document()

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(11)

    # Заголовок
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = title.add_run("ФОРМА 1. «Самофотография рабочего дня»")
    r.bold = True
    r.font.size = Pt(12)

    def field(label: str, value: str):
        p = doc.add_paragraph()
        p.add_run(f"{label}: ").bold = True
        p.add_run(value)

    field("Дата", display_date(report_date))
    field("ФИО", config.FIO)
    field("Должность", config.POSITION)
    field("Структурное подразделение", config.DEPARTMENT)

    # График работы
    doc.add_paragraph()
    gp = doc.add_paragraph()
    gp.add_run("График работы").bold = True

    if res.work_start is not None and res.work_end is not None:
        field(
            "  Рабочий день",
            f"начало {fmt_hhmm(res.work_start)}, "
            f"окончание {fmt_hhmm(res.work_end)}, "
            f"длительность {fmt_hms(res.span_minutes)}",
        )
    if res.lunch_start is not None and res.lunch_end is not None:
        field(
            "  Перерыв",
            f"начало {fmt_hhmm(res.lunch_start)}, "
            f"окончание {fmt_hhmm(res.lunch_end)}, "
            f"длительность {fmt_hms(res.lunch_minutes)}",
        )
    else:
        field("  Перерыв", "не указан")

    # Таблица
    doc.add_paragraph()
    headers = [
        "№ п/п",
        "Проделанная работа / деятельность",
        "Начало",
        "Окончание",
        "Длительность",
        "Примечание",
    ]
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    for col, h in enumerate(table.rows[0].cells):
        _set_cell(h, headers[col], bold=True)

    for idx, e in enumerate(res.entries, start=1):
        cells = table.add_row().cells
        _set_cell(cells[0], str(idx))
        _set_cell(cells[1], e.desc)
        _set_cell(cells[2], fmt_hhmm(e.start_min))
        _set_cell(cells[3], fmt_hhmm(e.end_min))
        _set_cell(cells[4], fmt_hms(e.duration_min))
        _set_cell(cells[5], "Обед / перерыв" if e.is_lunch else "")

    # Итоги
    doc.add_paragraph()
    totals = [
        ("ИТОГО затрат рабочего времени", fmt_hms(res.work_minutes)),
        ("В том числе работа без компьютера", fmt_hms(0)),
        ("Работа в офисе работодателя", fmt_hms(res.work_minutes)),
        ("Переработка", fmt_hms(res.overtime_minutes)),
    ]
    for label, value in totals:
        p = doc.add_paragraph()
        p.add_run(f"{label}: ").bold = True
        p.add_run(value)

    return doc


def to_bytes(doc: Document) -> bytes:
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def save(doc: Document, path) -> None:
    doc.save(str(path))
