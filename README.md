# Work Report Server

Локальный веб-сервис для генерации ежедневного отчёта
«Самофотография рабочего дня» в DOCX и постановки письма в очередь
на отправку через корпоративную Zimbra.

Работает на домашнем Windows-ПК. Доступ с телефона — через локальную
сеть или Tailscale. Внешние нейросети не используются.

## Возможности (MVP)

1. Форма: дата + текст отчёта.
2. Парсинг строк `09:00-10:30 - описание` (тире `-`, `–`, `—`).
3. Проверка времени: пересечения, пробелы, длительность, обед, порядок.
4. Предпросмотр с длительностями и предупреждениями.
5. Генерация DOCX и скачивание.
6. Постановка письма в очередь отправки.
7. Если Zimbra недоступна (нет VPN) — статус `send_pending`.
8. Фоновый воркер каждые 2 минуты дошлёт письма из очереди.
9. История отчётов, статусы, кнопка «Повторить отправку».

> В MVP письмо уходит на адрес из `MAIL_TO` (по умолчанию ваш Gmail) —
> для проверки работы. Автоотправки без подтверждения нет.

## Требования

- Windows 10/11
- Python 3.11+

## Установка и запуск (Windows PowerShell)

```powershell
cd C:\Users\erere\Desktop\auto-otchet\work-report-server

# 1. Виртуальное окружение
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Зависимости
python -m pip install --upgrade pip
pip install -r requirements.txt

# 3. Конфиг
copy .env.example .env
notepad .env        # заполнить пароли, MAIL_TO, APP_PASSWORD

# 4. Запуск
python -m uvicorn app.main:app --host 0.0.0.0 --port 8765
```

Либо просто двойной клик по **`run.bat`** — он сам создаст venv,
установит зависимости, скопирует `.env` и запустит сервис.

Открыть на ПК: <http://localhost:8765>

> Если `Activate.ps1` ругается на политику выполнения:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

## Настройка .env

| Переменная | Назначение |
|---|---|
| `REPORT_FIO/POSITION/DEPARTMENT` | данные в шапке DOCX |
| `SMTP_HOST/PORT` | SMTP-сервер (587 STARTTLS или 465 SSL) |
| `SMTP_LOGIN/PASSWORD` | учётка SMTP (пароль только здесь, не логируется) |
| `SMTP_LABEL` | подпись сервера в интерфейсе (`Gmail` / `Zimbra`) |
| `MAIL_FROM` | адрес отправителя (для Gmail = `SMTP_LOGIN`) |
| `MAIL_TO` | получатель (для теста — другой ваш адрес) |
| `MAIL_CC` | копия (необязательно) |
| `MAIL_SUBJECT_TEMPLATE` | тема, `{date}` → дата ДД.ММ.ГГГГ |
| `APP_PASSWORD` | пароль для входа на страницы (обязательно сменить) |
| `DATA_DIR/OUTPUT_DIR` | папки БД и готовых DOCX |

Старые имена `ZIMBRA_SMTP_HOST/ZIMBRA_PORT/ZIMBRA_LOGIN/ZIMBRA_PASSWORD`
тоже поддерживаются как запасной алиас.

`.env` уже в `.gitignore` — пароли в репозиторий не попадут.

### Тест: со своего Gmail на свой Gmail

В `.env.example` уже заполнен тестовый профиль Gmail. Нужно:

1. Включить на Gmail-аккаунте-отправителе **2-Step Verification**.
2. Создать **App Password**: <https://myaccount.google.com/apppasswords>
   (16 символов; вставлять в `SMTP_PASSWORD` **без пробелов**).
   Обычный пароль аккаунта по SMTP не работает.
3. В `.env` указать:
   - `SMTP_LOGIN` и `MAIL_FROM` — Gmail-отправитель;
   - `SMTP_PASSWORD` — App Password;
   - `MAIL_TO` — второй ваш Gmail-получатель.
4. VPN для Gmail не нужен — SMTP доступен сразу, письмо уйдёт без очереди.

Для боевого режима в `.env` раскомментируйте профиль Zimbra и уберите
тестовый (Zimbra доступна только при включённом рабочем VPN).

## Доступ с телефона

### Локальная сеть
1. Узнать IP ПК: `ipconfig` → `IPv4-адрес` (напр. `192.168.1.50`).
2. На телефоне (та же сеть): `http://192.168.1.50:8765`
3. Разрешить порт в брандмауэре Windows при первом запросе.

### Tailscale (рекомендуется вне дома)
1. Установить Tailscale на ПК и телефон, войти в один аккаунт.
2. IP ПК в Tailscale: `tailscale ip -4` (напр. `100.x.y.z`).
3. На телефоне: `http://100.x.y.z:8765`

При входе сервис спросит `APP_PASSWORD` (запоминается на 30 дней
в cookie). В публичный интернет порт **не пробрасывать**.

## Про Zimbra и VPN

- Zimbra доступна только при включённом отдельном рабочем VPN
  (его вы включаете вручную).
- Сервис сам проверяет доступность `ZIMBRA_SMTP_HOST:PORT`.
- Письма ставятся в очередь и уходят, когда SMTP станет доступен.
- Статус Zimbra и статусы отчётов видны в шапке и в «Истории».

## Автозапуск через Task Scheduler

1. «Планировщик заданий» → «Создать задачу…».
2. **Общие**: имя `WorkReportServer`; «Выполнять с наивысшими правами».
3. **Триггеры**: «При входе в систему».
4. **Действия**: «Запуск программы»
   - Программа: `C:\Users\erere\Desktop\auto-otchet\work-report-server\run.bat`
   - Рабочая папка: `C:\Users\erere\Desktop\auto-otchet\work-report-server`
5. **Условия**: снять «Запускать только при питании от сети».
6. ОК.

Через PowerShell (от администратора):

```powershell
$p = "C:\Users\erere\Desktop\auto-otchet\work-report-server"
schtasks /Create /TN WorkReportServer /SC ONLOGON /RL HIGHEST `
  /TR "$p\run.bat" /F
```

## Структура проекта

```
work-report-server/
  app/
    main.py            FastAPI: страницы и маршруты
    config.py          загрузка .env
    parser.py          разбор строк времени
    validator.py       проверки времени
    docx_generator.py  сборка DOCX (python-docx)
    mailer.py          SMTP Zimbra + проверка доступности
    database.py        SQLite (reports)
    queue_worker.py    фоновая отправка из очереди
    auth.py            вход по APP_PASSWORD (cookie)
    reviewer/          проверка формулировок (этап 2 — Ollama)
    templates/         HTML
  templates_docx/      место под docxtpl-шаблон (опционально)
  data/                SQLite-база
  output/              сгенерированные DOCX
  .env.example  .gitignore  requirements.txt  run.bat  README.md
```

## Маршруты

| Метод | Путь | Назначение |
|---|---|---|
| GET | `/` | форма отчёта |
| POST | `/preview` | разбор + проверка + предпросмотр |
| POST | `/generate` | сгенерировать и скачать DOCX |
| POST | `/queue-send` | сохранить + поставить в очередь |
| POST | `/retry-send/{id}` | повторная отправка |
| GET | `/history` | история отчётов |
| GET | `/download/{id}` | скачать сохранённый DOCX |
| GET | `/health` | проверка живости (без авторизации) |
| GET | `/zimbra-status` | доступность SMTP Zimbra (JSON) |
| GET/POST | `/login`, `/logout` | вход/выход |

## Этап 2 (план)

См. раздел в ответе ассистента: локальная LLM (Ollama/LM Studio),
улучшение UI, Windows- и пуш-уведомления на телефон.
