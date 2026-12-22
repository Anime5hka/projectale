<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/banner-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/banner-light.png">
    <img src="docs/assets/banner-light.png" alt="Projectale" width="560">
  </picture>
</p>

<p align="center"><strong>Тренер для тех, кто делает программы с ИИ.</strong></p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-0b6e6a?style=flat-square" alt="Лицензия MIT"></a>
  <a href="https://github.com/Anime5hka/projectale/releases"><img src="https://img.shields.io/github/v/release/Anime5hka/projectale?include_prereleases&amp;style=flat-square&amp;color=0b6e6a" alt="Версия на GitHub"></a>
  <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/python-3.10%2B-0b6e6a?style=flat-square" alt="Python 3.10+"></a>
  <a href="docs/claude-code.ru.md"><img src="https://img.shields.io/badge/Claude%20Code-plugin-0b6e6a?style=flat-square" alt="Плагин для Claude Code"></a>
</p>

<p align="center">
  <a href="#установка">Установка</a> ·
  <a href="#как-это-работает">Как это работает</a> ·
  <a href="docs/README.ru.md">Документация</a> ·
  <a href="https://github.com/Anime5hka/projectale/issues">Issues</a> ·
  <a href="README.md">English</a>
</p>

Projectale — плагин для Claude Code, который учит тебя на твоей же работе. Он разбирает твои сессии, показывает, где запрос мог быть лучше, и задаёт короткие вопросы по коду, который ИИ только что для тебя написал.

Это не курс с нуля. Он для тех, кто уже делает проекты с ИИ-агентом и хочет понимать, что выпускает, и лучше это просить.

![Вопрос Projectale над строкой ввода в Claude Code](docs/assets/claude-code.png)

## Как это работает

1. **Спрашивает.** Пока Claude работает, над строкой ввода появляется короткий вопрос. Он о понятии из файла, который ИИ только что правил, и задан в общем виде, чтобы ты учил идею, а не свой проект. Отвечаешь цифрой 1, 2 или 3 в пустой строке ввода.
2. **Разбирает.** `/projectale analyze` находит запросы, где помогли бы более чёткая задача, шаг поменьше или проверка. Цитирует их, говорит, чем это обернулось в сессии, и предлагает запрос получше.
3. **Показывает план.** С `/projectale plan on` Claude перед каждой задачей пишет, как он тебя понял: цель, шаги, что предполагает и как проверит. Большую задачу делает только после твоего «да».
4. **Повторяет.** Вопросы с ошибкой возвращаются через 3, 10 и 20 дней. Верный ответ наугад тоже возвращается.

**Опирается на практики.** Каждое замечание привязано к одной из 123 практик из документации [Anthropic](https://code.claude.com/docs/en/best-practices) (44), [OpenAI](https://learn.chatgpt.com/codex/prompting) (45) и [Google](https://aistudio.google.com/docs/prompting-strategies) (34), и у каждой есть ссылка на источник. Разбор называет только то, что может показать в сессии.

**Видно, что ты не сказал.** Строка «Предполагаю» в плане показывает, чего не было в твоём сообщении. Обычно именно на это потом указал бы разбор, а так ты видишь это сразу, пока исправить дёшево.

## Что ты знаешь

Каждое понятие, о котором тебя спрашивали, попадает в граф знаний: знаю хорошо, учу или стоит повторить. «Знаю хорошо» требует верных ответов с разницей хотя бы в 3 дня, так что одна удачная догадка не считается. Уверенные, но неверные ответы видны отдельно.

`/projectale` открывает дашборд с графом, прогрессом и отчётами по каждой сессии.

![Страница «Знания» в дашборде](docs/assets/knowledge-top.png)

## Установка

```
/plugin install projectale --marketplace Anime5hka/projectale
```

- **Нужно:** Claude Code 2.1.335 или новее и Python 3.10 или новее.
- **Начать:** перезапусти Claude Code и напиши в проекте `/projectale on`.
- **Обновить:** `claude plugin update projectale@projectale` в терминале, потом перезапусти Claude Code.

**Пусть агент поставит сам.** Вставь это в Claude Code или другого агента, у которого есть терминал. Он пройдёт все шаги и расскажет, что сделал.

```text
Установи Projectale, плагин для Claude Code, и включи его в этом проекте.
Следуй SKILL.md и docs/claude-code.ru.md из https://github.com/Anime5hka/projectale
Спроси меня, прежде чем разрешать Projectale этот проект.
Никогда не вставляй ключи, токены и пароли в команды, issues и этот чат.
Потом проверь, что всё работает, и перечисли, что сделано.
```

Первый вопрос появится после того, как Claude поправит код в этой папке. Клавиши и команды — в разделе [Внутри Claude Code](docs/claude-code.ru.md), работа без плагина — в [командах для терминала](docs/terminal.ru.md).

## Твои данные

- **Нам ничего не отправляется.** Ни серверов, ни аккаунтов, ни аналитики.
- **Всё хранится у тебя.** Отчёты, вопросы и ответы лежат в `~/.projectale/`, и читать их можешь только ты.
- **Твой Claude Code.** Работу ИИ делает твой же Claude Code и тратит твои лимиты, только в проектах, которые ты разрешил.
- **Открытый код.** Промпты и практики — обычные файлы, их можно прочитать. Лицензия MIT.

## Разработка и поддержка

```bash
python -m unittest discover -s tests
claude plugin test .
```

Все руководства — в [оглавлении документации](docs/README.ru.md), карта кода — в [разработке](docs/development.ru.md), а что именно читает Claude — в разделе [Твои данные](docs/privacy.ru.md).

Projectale — ранняя версия. Вопросы, ошибки и идеи: [GitHub Issues](https://github.com/Anime5hka/projectale/issues).
