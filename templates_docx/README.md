# templates_docx

В MVP документ собирается программно через **python-docx**
(`app/docx_generator.py`) и бинарный шаблон не требуется.

Если в будущем понадобится точная вёрстка по корпоративной форме:

1. Положите сюда `report_template.docx` с плейсхолдерами `docxtpl`
   (Jinja-синтаксис в самом DOCX, например `{{ fio }}`, `{% for r in rows %}`).
2. Добавьте `docxtpl` в `requirements.txt`.
3. В `app/docx_generator.py` добавьте ветку: если файл шаблона существует —
   рендерить через `docxtpl`, иначе — текущая программная сборка.

Интерфейс функций (`build_document`, `to_bytes`, `save`) менять не нужно.
