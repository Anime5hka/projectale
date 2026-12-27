# Разработка

[English](development.md) · [Документация](README.ru.md)

Общую картину даёт схема того, [как всё устроено](README.ru.md#как-всё-устроено). В [AGENTS.md](../AGENTS.md) есть путь данных и таблица ключевых файлов (на английском).

Запусти тесты:

```
python -m unittest discover -s tests -v
claude plugin test .
```

Ruff и pre-commit нужны только для разработки, сама программа их не импортирует. Так ты их поставишь и включишь проверку перед каждым коммитом:

```
pip install -e ".[dev]"
pre-commit install
pre-commit run --all-files   # или просто: ruff check .
```

Хуки запускают `ruff check --fix`, обычные проверки файлов (пробелы в конце строк, JSON/YAML/TOML, большие файлы) и detect-secrets, который ищет ключи и пароли. `ruff format` не запускай: у кода свой стиль.

CI на GitHub нет, проверки идут на твоём компьютере. Перед пушем запусти `sh scripts/check.sh`: он берёт последний коммит и прогоняет ruff, тесты плагина, проверку его типов и, если есть Docker, тесты программы на Python 3.10 и 3.13. Чтобы он запускался при каждом пуше:

```bash
ln -s ../../scripts/check.sh .git/hooks/pre-push
```

## Карта кода

```
projectale/
  adapters/        — превращают логи инструментов в сессии (Claude Code)
  models.py        — модель данных: Session, Message, Report, Finding
  techniques.json  — лучшие практики с источниками (Anthropic, OpenAI, Google); русские тексты в techniques.ru.json
  techniques.py    — загружает практики и фреймворки; MERGED — какие практики слиты с двойниками
  config.py        — где лежат данные (~/.projectale или PROJECTALE_DATA_DIR)
  frameworks.json  — фреймворки мышления и постановки задач
  redact.py        — скрывает секреты перед отправкой
  analyzer.py      — собирает запрос, проверяет ответ модели
  sessions.py      — находит сессии и какие из них новые
  assumptions.py   — раскладывает по видам, что Claude предполагает в планах («Предполагаю:»), для страницы прогресса
  exercises.py     — вопросы по твоему коду и разбор ответов
  profile.py       — profile.json: твои уровни, что знаешь и пробелы, по ним составляются вопросы
  technologies.py  — какие технологии в файле и насколько сложным будет следующий вопрос
  quiz.py          — выбирает файл для вопроса, заранее готовит следующий вопрос
  review.py        — снова задаёт вопросы с ошибкой, день выбирает FSRS
  _vendor/fsrs/    — копия py-fsrs (MIT), руками не правим
  consent.py       — один раз в каждом проекте спрашивает, прежде чем что-то отправить
  hook.py          — удаляет хук версии 0.2
  feedback.py      — собирает текст, который можно отправить авторам
  ui.py            — оформление в терминале
  llm.py           — вызывает `claude -p`
  storage.py       — локальное хранилище SQLite
  dashboard.py     — локальный сайт (dashboard.css, dashboard.js, logo.svg)
  graph.js         — рисует карту знаний на холсте (canvas) по строкам таблицы под ней
  fonts/           — Geologica и JetBrains Mono (OFL) для локального сайта
  browser_analysis.py — разбирает сессии из дашборда в фоне
  i18n.py          — тексты на английском и русском
  knowledge.py     — уровень знания по каждому понятию и какие понятия связаны на карте
  __main__.py      — команды
.claude-plugin/    — манифест плагина и маркетплейс, где он опубликован
hooks/             — хуки плагина: вопросы над строкой ввода, команды /projectale, режим плана
types/             — типы состояния плагина
tests/             — юнит-тесты
```

Projectale — отдельная программа на Python (стандартная библиотека и копия FSRS). Плагин Claude Code — тонкий слой поверх неё: `hooks/register.tsx` запускает программу из папки плагина и показывает её вопросы над строкой ввода.

Projectale под [лицензией MIT](../LICENSE). Pull request'ы приветствуются: правила в [CONTRIBUTING.md](../CONTRIBUTING.md) (на английском).
