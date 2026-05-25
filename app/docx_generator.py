"""Генерация DOCX «Самофотография рабочего дня».

Если в ``templates_docx/report_template.docx`` лежит готовая форма —
она заполняется по ячейкам (метки находятся по тексту, под данные
клонируется пустая строка). Если шаблона нет — собираем документ
программно (резервный путь, формат проще).
"""
import datetime
import io
from copy import deepcopy
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

from . import config
from .parser import fmt_hhmm, fmt_hms
from .validator import ValidationResult

TEMPLATE_PATH = (
    Path(__file__).resolve().parent.parent
    / "templates_docx"
    / "report_template.docx"
)
TABLE_FONT_PT = 8.5  # для резервной программной сборки


def display_date(report_date: str) -> str:
    """``2026-05-19`` -> ``19.05.2026``. Если формат иной — вернуть как есть."""
    try:
        return datetime.datetime.strptime(report_date, "%Y-%m-%d").strftime("%d.%m.%Y")
    except ValueError:
        return report_date


def report_filename(report_date: str) -> str:
    """Базовое имя DOCX (без расширения) по шаблону из .env."""
    return config.REPORT_FILENAME_TEMPLATE.format(date=display_date(report_date))


# ---------- Главный диспетчер ----------
def build_document(report_date: str, res: ValidationResult) -> Document:
    if TEMPLATE_PATH.exists():
        return _fill_template(report_date, res)
    return _build_programmatic(report_date, res)


def to_bytes(doc: Document) -> bytes:
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def save(doc: Document, path) -> None:
    doc.save(str(path))


# ---------- Заполнение готового шаблона ----------
def _set_cell_text(cell, text: str) -> None:
    """Записать текст, сохранив форматирование первого run/параграфа."""
    text = "" if text is None else str(text)
    # лишние параграфы убрать
    for p in cell.paragraphs[1:]:
        p._element.getparent().remove(p._element)
    p = cell.paragraphs[0]
    if p.runs:
        p.runs[0].text = text
        for r in p.runs[1:]:
            r._element.getparent().remove(r._element)
    else:
        p.add_run(text)


def _row_starts_with(row, *prefixes: str) -> bool:
    """Первая непустая ячейка начинается с одного из префиксов (без регистра)."""
    for cell in row.cells:
        t = cell.text.strip().lower()
        if not t:
            continue
        return any(t.startswith(p.lower()) for p in prefixes)
    return False


def _find_row(table, *prefixes: str) -> int:
    for i, row in enumerate(table.rows):
        if _row_starts_with(row, *prefixes):
            return i
    return -1


def _value_cell(row):
    """Первая пустая ячейка ПОСЛЕ ячейки с текстом-меткой."""
    seen_label = False
    for c in row.cells:
        if c.text.strip():
            seen_label = True
        elif seen_label:
            return c
    return row.cells[-1]


def _fill_template(report_date: str, res: ValidationResult) -> Document:
    doc = Document(str(TEMPLATE_PATH))
    table = doc.tables[0]

    # 1) Шапка — поля по меткам
    i_date = _find_row(table, "на дату", "за дату", "дата")
    i_fio  = _find_row(table, "ф.и.о", "ф. и. о", "ф. и.о", "ф.и. о", "фио")
    i_pos  = _find_row(table, "должность")
    i_dep  = _find_row(table, "структурное подразделение", "подразделение")
    i_day  = _find_row(table, "рабочий день")
    i_brk  = _find_row(table, "перерыв")
    i_tot  = _find_row(table, "итого затрат")
    i_npc  = _find_row(table, "в том числе работа без компьютера",
                       "работа без компьютера")
    i_off  = _find_row(table, "в том числе работа в офисе",
                       "работа в офисе")
    i_ovr  = _find_row(table, "в том числе переработка", "переработка")

    if i_date >= 0:
        _set_cell_text(_value_cell(table.rows[i_date]), display_date(report_date))
    if i_fio >= 0:
        _set_cell_text(_value_cell(table.rows[i_fio]), config.FIO)
    if i_pos >= 0:
        _set_cell_text(_value_cell(table.rows[i_pos]), config.POSITION)
    if i_dep >= 0:
        _set_cell_text(_value_cell(table.rows[i_dep]), config.DEPARTMENT)

    # 2) График работы — три значения (начало/окончание/длительность)
    def _fill_schedule(row, start, end, dur):
        if start is not None:
            _set_cell_text(row.cells[2], fmt_hhmm(start))
        if end is not None:
            _set_cell_text(row.cells[3], fmt_hhmm(end))
        _set_cell_text(row.cells[4], fmt_hms(dur))

    if i_day >= 0 and res.work_start is not None:
        _fill_schedule(
            table.rows[i_day], res.work_start, res.work_end, res.span_minutes
        )
    if i_brk >= 0 and res.lunch_start is not None:
        _fill_schedule(
            table.rows[i_brk], res.lunch_start, res.lunch_end, res.lunch_minutes
        )

    # 3) Данные — найти пустую строку перед «ИТОГО» (это шаблонная строка),
    #    клонировать столько раз, сколько нужно, и заполнить.
    i_data = -1
    if i_tot > 0:
        for j in range(i_tot - 1, max(i_brk, -1), -1):
            row = table.rows[j]
            if all(not c.text.strip() for c in row.cells):
                i_data = j
                break

    shift = 0
    if i_data >= 0 and res.entries:
        template_tr = table.rows[i_data]._tr
        last_tr = template_tr
        for _ in range(len(res.entries) - 1):
            new_tr = deepcopy(template_tr)
            last_tr.addnext(new_tr)
            last_tr = new_tr

        rows = table.rows  # обновится после вставок
        for idx, e in enumerate(res.entries):
            r = rows[i_data + idx]
            _set_cell_text(r.cells[0], str(idx + 1))
            _set_cell_text(r.cells[1], e.desc)
            _set_cell_text(r.cells[2], fmt_hhmm(e.start_min))
            _set_cell_text(r.cells[3], fmt_hhmm(e.end_min))
            _set_cell_text(r.cells[4], fmt_hms(e.duration_min))
            if len(r.cells) > 5:
                _set_cell_text(r.cells[5], "обед" if e.is_lunch else "")
        shift = len(res.entries) - 1

    # 4) Итоги — индексы сместились на shift
    def _fill_total(idx: int, value: str) -> None:
        if idx < 0:
            return
        _set_cell_text(_value_cell(table.rows[idx + shift]), value)

    _fill_total(i_tot, fmt_hms(res.work_minutes))
    _fill_total(i_npc, fmt_hms(0))
    _fill_total(i_off, fmt_hms(res.work_minutes))
    _fill_total(i_ovr, fmt_hms(res.overtime_minutes))

    return doc


# ---------- Резервная программная сборка (если шаблона нет) ----------
def _set_cell(cell, text: str, *, bold: bool = False, size: float = TABLE_FONT_PT):
    cell.text = ""
    p = cell.paragraphs[0]
    run = p.add_run(text)
    run.bold = bold
    run.font.size = Pt(size)
    run.font.name = "Times New Roman"


def _build_programmatic(report_date: str, res: ValidationResult) -> Document:
    doc = Document()

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(11)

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
