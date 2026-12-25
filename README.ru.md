<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/banner-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/banner-light.png">
    <img src="docs/assets/banner-light.png" alt="Projectale" width="560">
  </picture>
</p>

<p align="center"><strong>Тренер для тех, кто делает программы с ИИ.</strong></p>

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

Projectale — плагин для Claude Code, который учит на твоей же работе. Он задаёт короткие вопросы о технологиях в коде, который только что написал ИИ. Ещё он показывает места, где можно было лучше сформулировать задачу, проверить результат или разбить работу на шаги.

![Вопрос Projectale над строкой ввода в Claude Code](docs/assets/claude-code.png)

## Как это работает

- **Вопросы.** Пока Claude работает, появляется вопрос с четырьмя ответами. Верный один.
- **Подсказка.** Если уверенности нет, открой подсказку до ответа. Если объяснение непонятно, попроси объяснить проще.
- **Разбор.** `/projectale analyze` проходит по сессии, находит такие места и показывает, как спросить лучше.
- **План.** После `/projectale plan on` Claude сначала пишет, как понял задачу.
- **Повторение.** Вопросы с ошибкой возвращаются позже, день выбирает [FSRS](https://github.com/open-spaced-repetition), алгоритм из Anki.

Разбор опирается на [84 практики](projectale/techniques.json) из документации Anthropic, OpenAI и Google, у каждой есть ссылка на источник.

`/projectale` открывает дашборд с прогрессом и знаниями:

![Страница «Знания» в дашборде](docs/assets/knowledge-top-ru.png)

## Установка

```
/plugin install projectale --marketplace Anime5hka/projectale
```

Перезапусти Claude Code и напиши в проекте `/projectale on`. Нужны Claude Code 2.1.335+ и Python 3.10+. Или попроси своего агента установить всё по [SKILL.md](SKILL.md).

Чтобы обновить, запусти `claude plugin update projectale@projectale` и перезапусти Claude Code. Без плагина есть [команды для терминала](docs/terminal.ru.md).

## Твои данные

Нам ничего не отправляется. Работу ИИ делает твой Claude Code, на твоих лимитах и только в проектах, где есть твоё разрешение. Всё хранится в `~/.projectale/`. [Что читает Claude](docs/privacy.ru.md)

## Ещё

[Документация](docs/README.ru.md) · [Разработка](docs/development.ru.md) · [Изменения](CHANGELOG.md) · [Сообщить о проблеме](https://github.com/Anime5hka/projectale/issues)

[Лицензия MIT](LICENSE)
