<p align="center">
  <img src="docs/assets/banner.png" alt="Projectale" width="560">
</p>

<p align="center"><strong>Код пишет Claude,<br>но решаешь всё равно ты.</strong></p>

<p align="center">
  <a href="LICENSE"><img src="docs/assets/badge-license.svg" alt="Лицензия MIT"></a>
  <a href="https://github.com/Anime5hka/projectale/releases"><img src="docs/assets/badge-release.svg" alt="Версия на GitHub"></a>
  <a href="https://www.python.org/downloads/"><img src="docs/assets/badge-python.svg" alt="Python 3.10+"></a>
  <a href="docs/claude-code.ru.md"><img src="docs/assets/badge-claude-code.svg" alt="Плагин для Claude Code"></a>
</p>

<p align="center">
  <a href="#установка">Установка</a> ·
  <a href="#как-это-работает">Как это работает</a> ·
  <a href="docs/README.ru.md">Документация</a> ·
  <a href="https://github.com/Anime5hka/projectale/issues">Issues</a> ·
  <a href="README.md">English</a>
</p>

Если задача размыта, Claude угадывает. Если ты не понимаешь код, ты не заметишь, что он угадал неправильно.

Projectale — плагин для Claude Code, который учит разработке и постановке задач для ИИ на твоём же проекте.

![Вопрос Projectale над строкой ввода в Claude Code](docs/assets/claude-code-ru.png)

## Установка

```
/plugin install projectale --marketplace Anime5hka/projectale
```

Перезапусти Claude Code и напиши в проекте `/projectale on`. Нужны Claude Code 2.1.335+ и Python 3.10+. Или попроси своего агента установить всё по [SKILL.md](SKILL.md).

Чтобы обновить, запусти `claude plugin update projectale@projectale` и перезапусти Claude Code. Без плагина есть [команды для терминала](docs/terminal.ru.md).

## Как это работает

Включи вопросы командой `/projectale on` и работай как обычно. Пока Claude занят, над строкой ввода появится короткий вопрос о технологиях в твоём коде: четыре ответа и подсказка. Темы берутся из [списка на 1839 тем](projectale/sources.json), собранного по System Design Primer, документации React и PostgreSQL и другим открытым источникам, и к каждой есть ссылка, где почитать. Вопрос с ошибкой вернётся на следующий день.

После сессии запусти `/projectale analyze`. Projectale покажет, чего не хватило и как лучше ставить задачи, разбивать их на шаги, продумывать архитектуру и проверять результат. Советы взяты из [84 практик](projectale/techniques.json) в документации Anthropic, OpenAI и Google, у каждой есть ссылка на источник.

Чем больше ты знаешь о технологиях, тем конкретнее задачи ты даёшь ИИ и тем лучше выходит проект.

Чтобы поймать неверную догадку ещё до начала работы, включи `/projectale plan on`: Claude сначала напишет, как понял задачу.

`/projectale` открывает дашборд с прогрессом и знаниями:

![Страница «Знания» в дашборде](docs/assets/knowledge-top-ru.png)

## Твои данные

Нам ничего не отправляется. Работу ИИ делает твой Claude Code, на твоих лимитах и только в проектах, где есть твоё разрешение. Всё хранится в `~/.projectale/`. [Что читает Claude](docs/privacy.ru.md)

## Ещё

[Документация](docs/README.ru.md) · [Разработка](docs/development.ru.md) · [Изменения](CHANGELOG.md) · [Сообщить о проблеме](https://github.com/Anime5hka/projectale/issues)

[Лицензия MIT](LICENSE)
