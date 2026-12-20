<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/banner-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/banner-light.png">
    <img src="docs/assets/banner-light.png" alt="Projectale" width="560">
  </picture>
</p>

<p align="center"><strong>ИИ-тренер для тех, кто делает программы с ИИ, на своих же реальных проектах.</strong></p>

<p align="center">
  <a href="#установка">Установка</a> ·
  <a href="#как-это-работает">Как это работает</a> ·
  <a href="docs/README.ru.md">Документация</a> ·
  <a href="docs/privacy.ru.md">Твои данные</a> ·
  <a href="https://github.com/Anime5hka/projectale/issues">Issues</a> ·
  <a href="README.md">English</a>
</p>

<p align="center">
  <img alt="Плагин Claude Code" src="https://img.shields.io/badge/Claude_Code-%D0%BF%D0%BB%D0%B0%D0%B3%D0%B8%D0%BD-0b6e6a">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-0b6e6a">
  <img alt="Без зависимостей" src="https://img.shields.io/badge/%D0%B7%D0%B0%D0%B2%D0%B8%D1%81%D0%B8%D0%BC%D0%BE%D1%81%D1%82%D0%B8-%D0%BD%D0%B5%D1%82-0b6e6a">
  <img alt="Английский и русский" src="https://img.shields.io/badge/%D1%8F%D0%B7%D1%8B%D0%BA-EN%20%7C%20RU-0b6e6a">
  <img alt="Лицензия: MIT" src="https://img.shields.io/badge/%D0%BB%D0%B8%D1%86%D0%B5%D0%BD%D0%B7%D0%B8%D1%8F-MIT-0b6e6a">
  <img alt="Статус: ранняя версия" src="https://img.shields.io/badge/%D1%81%D1%82%D0%B0%D1%82%D1%83%D1%81-%D1%80%D0%B0%D0%BD%D0%BD%D1%8F%D1%8F_%D0%B2%D0%B5%D1%80%D1%81%D0%B8%D1%8F-e0a100">
</p>

Projectale читает твои сессии Claude Code, показывает, где можно было сработать лучше и что написать в следующий раз, и задаёт короткие вопросы о понятиях, которые использует твой код, прямо пока Claude работает.

Это не курс. Нужна база: ты уже работал с ИИ-агентом и немного знаешь программирование. Дальше Projectale тренирует тебя на том, что ты и так делаешь.

![Вопрос Projectale над строкой ввода в Claude Code, пока Claude отвечает](docs/assets/claude-code.png)

## Как это работает

1. **Смотрит.** Ты работаешь в Claude Code как обычно. Projectale читает только сессии проектов, где ты написал `/projectale on`.
2. **Спрашивает.** Пока Claude работает, над строкой ввода появляется короткий вопрос: о понятии из файла, который ИИ только что правил, в общем виде, чтобы ты учил саму идею, а не заучивал проект. Нажми `1`–`3` в пустой строке ввода (без Enter), `4`, если не знаешь, сначала `5`, если угадываешь.
3. **Разбирает.** `/projectale analyze` находит запрос, где помогли бы более чёткая задача, шаг поменьше или проверка, цитирует его, говорит, чем это обернулось в этой сессии, и даёт запрос получше на следующий раз. К каждому замечанию есть практика из документации Anthropic, OpenAI и Google.
4. **Показывает, как тебя поняли.** С `/projectale plan on` Claude начинает каждую задачу с того, что понял, что сделает, что предполагает и как проверит, а большую делает только после твоего «да». [Подробнее](docs/claude-code.ru.md#как-claude-тебя-понял).
5. **Запоминает.** Вопросы с ошибкой возвращаются через 3, 10 и 20 дней. Граф знаний показывает, что ты знаешь хорошо, что учишь и где был уверен, но ошибся.

<table>
  <tr>
    <td width="50%" valign="top"><img src="docs/assets/dashboard-top.png" alt="Страница «Прогресс»: следующая практика, которую стоит попробовать, и запрос получше, который можно скопировать"></td>
    <td width="50%" valign="top"><img src="docs/assets/knowledge-top.png" alt="Страница «Знания»: граф понятий, которые ты знаешь хорошо или которые стоит повторить"></td>
  </tr>
  <tr>
    <td align="center"><sub><b>Прогресс:</b> что попробовать дальше, с запросом, который можно скопировать</sub></td>
    <td align="center"><sub><b>Знания:</b> все понятия, о которых тебя спрашивали</sub></td>
  </tr>
</table>

<sub>Скриншоты дашборда с примерными данными.</sub>

## Установка

Нужны [Claude Code](https://code.claude.com) (с выполненным входом, версия 2.1.335 или новее) и [Python 3.10+](https://www.python.org/downloads/). Больше ничего: программа уже внутри плагина.

```
/plugin install projectale --marketplace Anime5hka/projectale
```

1. Перезапусти Claude Code (закрой и открой снова), иначе команды `/projectale` ещё не будет.
2. В проекте, где хочешь вопросы, напиши `/projectale on`.
3. Работай дальше. Первый вопрос появится после того, как Claude поправит код в этой папке. `/projectale` открывает дашборд.

Обновить потом: `/plugin marketplace update projectale`. Удобнее в терминале? Смотри [Команды для терминала](docs/terminal.ru.md).

## Твои данные

- **Нам ничего не отправляется.** У Projectale нет своих серверов, аккаунтов и аналитики.
- Всё хранится у тебя на компьютере в `~/.projectale/`, и читать это можешь только ты.
- Работу ИИ делает твой же Claude Code и тратит твои лимиты, только в проектах, где ты написал `/projectale on`.

Подробнее: [Твои данные](docs/privacy.ru.md).

## Документация

| | |
|---|---|
| [Внутри Claude Code](docs/claude-code.ru.md) | Клавиши, команды `/projectale`, дашборд |
| [Вопросы и уровни](docs/questions.ru.md) | О чём спрашивает, повторы, что значит «Знаю хорошо» |
| [Твои данные](docs/privacy.ru.md) | Что где хранится; удаление |
| [Команды для терминала](docs/terminal.ru.md) | Установка через pip, работа без плагина |
| [Разработка](docs/development.ru.md) | Тесты и карта кода |

## Статус

Версия ранняя, проверялась на Windows и Linux. Точность анализа ещё не измерена: в дашборде и командой [`rate`](docs/terminal.ru.md) можно отметить, верны ли замечания.

Работает: сессии Claude Code, 49 практик с источниками, разбор сессий с помощью ИИ, дашборд, вопросы о понятиях из твоего кода, граф знаний, плагин Claude Code.

В планах: новое офлайн-демо, адаптер для Antigravity.

Нашёл ошибку или есть идея? [Открой issue](https://github.com/Anime5hka/projectale/issues/new/choose) или нажми «Отправить отзыв» внизу дашборда.

## Лицензия

[MIT](LICENSE). Пользуйся, меняй и делись свободно.
