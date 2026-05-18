# NeuroAgent — Universal AI Agent

Автономный AI-агент с доступом в интернет, инструментами для веб-разработки и OSINT.
Работает локально (Ollama) или через API (OpenRouter).

## Возможности

- **Веб-разработка**: создание сайтов по ТЗ (HTML/CSS/JS), генерация проектов
- **OSINT**: WHOIS, DNS, IP-геолокация, поиск юзернеймов, веб-поиск, чтение страниц
- **Shell**: выполнение команд (nmap, sherlock, theHarvester и др.)
- **Code Runner**: запуск Python-скриптов для кастомных инструментов
- **Файлы**: создание, чтение, запись файлов в рабочей директории
- **Интернет**: поиск через DuckDuckGo (без API-ключа), парсинг страниц

## Стек

| Компонент | Технологии |
|-----------|-----------|
| Backend | Python, FastAPI, uvicorn |
| LLM | OpenRouter API / Ollama (локально) |
| Поиск | DuckDuckGo (duckduckgo-search) |
| Парсинг | httpx, BeautifulSoup4 |
| Frontend | Vanilla HTML/CSS/JS, marked.js, highlight.js |

## Быстрый старт

```bash
# 1. Клонируем
git clone https://github.com/enjf8n/ai-agent.git
cd ai-agent

# 2. Виртуальное окружение
python -m venv .venv
source .venv/bin/activate   # Linux/Mac
# .venv\Scripts\activate    # Windows

# 3. Зависимости
pip install -r requirements.txt

# 4. Конфигурация
cp .env.example .env
# Откройте .env и вставьте свой OPENROUTER_API_KEY
# Или установите LLM_PROVIDER=ollama для локальной модели

# 5. Запуск
python run_agent.py
```

Откройте http://localhost:8090

## Режимы LLM

### OpenRouter (рекомендуется)
Мощные модели через API. Нужен API-ключ с [openrouter.ai](https://openrouter.ai).

```env
LLM_PROVIDER=openrouter
OPENROUTER_API_KEY=sk-or-v1-your-key
OPENROUTER_MODEL=deepseek/deepseek-chat
```

Бесплатные модели: `deepseek/deepseek-chat`, `google/gemini-flash-1.5-8b`

### Ollama (локально)
Полностью офлайн. Нужен [Ollama](https://ollama.ai).

```bash
# Установка Ollama (Linux)
curl -fsSL https://ollama.ai/install.sh | sh

# Скачать модель
ollama pull mistral    # 7B, ~4.1 GB
# или
ollama pull phi3       # 3.8B, ~2.3 GB (для слабых GPU)
```

```env
LLM_PROVIDER=ollama
OLLAMA_MODEL=mistral
OLLAMA_BASE_URL=http://localhost:11434
```

## Инструменты агента

| Инструмент | Описание |
|-----------|----------|
| `web_search` | Поиск в интернете (DuckDuckGo) |
| `web_reader` | Чтение и парсинг веб-страниц |
| `shell_exec` | Выполнение shell-команд (с allowlist) |
| `file_manager` | Работа с файлами (read/write/list/mkdir) |
| `code_runner` | Запуск Python-скриптов |
| `whois_lookup` | WHOIS-информация о домене |
| `dns_lookup` | DNS-записи (A, MX, NS, TXT и др.) |
| `ip_lookup` | IP-геолокация и сетевая информация |
| `username_search` | Поиск юзернейма на 16+ платформах |

## Архитектура

```
agent/
├── core.py              # ReAct-петля агента (Think → Act → Observe)
├── memory.py            # Память разговора
├── providers/
│   ├── base.py          # Абстрактный LLM-провайдер
│   ├── ollama_provider.py
│   └── openrouter_provider.py
├── tools/
│   ├── base.py          # Базовый класс инструмента
│   ├── registry.py      # Реестр инструментов
│   ├── web_search.py
│   ├── web_reader.py
│   ├── shell_exec.py
│   ├── file_manager.py
│   ├── code_runner.py
│   └── osint/
│       ├── whois_lookup.py
│       ├── dns_lookup.py
│       ├── ip_lookup.py
│       └── username_search.py
└── prompts/
    └── system.py        # Системные промпты

agent_server.py          # FastAPI сервер
config.py                # Конфигурация
run_agent.py             # Точка входа
static_agent/            # Веб-интерфейс
```

## API

| Метод | Путь | Описание |
|-------|------|----------|
| GET | `/api/agent/status` | Статус провайдера, список инструментов |
| POST | `/api/agent/chat` | Отправить задачу → SSE-стрим событий |
| GET | `/api/agent/history` | История разговоров |
| POST | `/api/agent/clear` | Очистить историю |
| POST | `/api/agent/config` | Обновить настройки (провайдер, модель) |
| GET | `/api/agent/files` | Список файлов в workspace |
| GET | `/api/agent/file?path=...` | Содержимое файла |

### SSE Events (POST /api/agent/chat)

- `thought` — мысль агента (что он планирует делать)
- `tool_call` — вызов инструмента (имя + параметры)
- `tool_result` — результат инструмента
- `answer` — финальный ответ (Markdown)
- `error` — ошибка
- `done` — поток завершён

## Безопасность

- Shell-команды ограничены allowlist (настраивается в config.py)
- Файловые операции ограничены рабочей директорией (workspace)
- API-ключи хранятся только в .env (не в коде)
- .env в .gitignore

## Для Kali Linux / WSL

Агент автоматически интегрируется с установленными OSINT-инструментами:

```bash
# Примеры задач:
"Выполни whois для домена example.com"
"Найди все DNS-записи для example.com"
"Проверь юзернейм 'john_doe' на всех платформах"
"Напиши Python-скрипт для сбора поддоменов"
"Запусти nmap -sV target.com"
```
