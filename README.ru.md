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

Projectale — плагин для Claude Code, который учит тебя на твоей же работе. Он смотрит твои сессии, показывает, где запрос можно было написать лучше, и задаёт короткие вопросы по коду, который ИИ только что написал.

Я делаю его, потому что при вайбкодинге код пишет ИИ, а объяснить, что там написано, ты часто не можешь. Так что это не курс с нуля. Он для тех, кто уже делает проекты с ИИ-агентом и хочет понимать, что выпускает, и лучше это просить.

![Вопрос Projectale над строкой ввода в Claude Code](docs/assets/claude-code.png)

## Как это работает

1. **Спрашивает.** Пока Claude работает, над строкой ввода появляется короткий вопрос. Он про понятие из файла, который ИИ только что правил (например, зачем программа пишет во временный файл и потом подменяет им оригинал), но задан в общем виде, так что пригодится и в следующем проекте. Чтобы ответить, нажми 1, 2 или 3 в пустой строке ввода.
2. **Разбирает.** Запусти после сессии `/projectale analyze`, и он найдёт запросы, где помогли бы задача почётче, шаг поменьше или быстрая проверка. Каждый он цитирует, говорит, чем тот обернулся в сессии, и предлагает, как попросить лучше.
3. **Показывает план.** Напиши `/projectale plan on`, и Claude перед каждой задачей будет говорить, как он тебя понял: цель, шаги, что он предполагает и как проверит. Большую задачу он начнёт только после твоего «да».
4. **Повторяет.** Вопросы с ошибкой возвращаются через 3, 10 и 20 дней. И верный ответ наугад тоже.

**Опирается на практики.** Каждое замечание привязано к одной из 92 практик из документации [Anthropic](https://code.claude.com/docs/en/best-practices) (44), [OpenAI](https://learn.chatgpt.com/codex/prompting) (36) и [Google](https://aistudio.google.com/docs/prompting-strategies) (12), и у каждой есть ссылка на источник. Если разбор не может показать место в твоей сессии, он об этом молчит.

**Видно, что ты упускаешь.** Строка «Предполагаю» в плане — это то, чего не было в твоём сообщении. Обычно именно это потом нашёл бы разбор, а тут ты видишь это сразу, пока исправить дёшево.

## Что ты знаешь

Каждое понятие, о котором тебя спрашивали, попадает в граф знаний: знаю хорошо, учу или стоит повторить. Для «знаю хорошо» нужны верные ответы с разницей хотя бы в 3 дня. Одна удачная догадка не прокатит. Уверенные, но неверные ответы собраны в отдельный список.

Напиши `/projectale`, и откроется дашборд с графом, прогрессом и отчётами по каждой сессии.

![Страница «Знания» в дашборде](docs/assets/knowledge-top-ru.png)

## Установка

```
/plugin install projectale --marketplace Anime5hka/projectale
```

Или пусть агент поставит всё сам. Вставь это в Claude Code или другого агента, у которого есть терминал, и он пройдёт все шаги и расскажет, что сделал.

```text
Установи Projectale (плагин для Claude Code) и включи его здесь.
Следуй SKILL.md и docs/claude-code.ru.md из
https://github.com/Anime5hka/projectale
Спроси меня, прежде чем разрешать Projectale этот проект.
Никогда не вставляй ключи, токены и пароли в команды,
issues и этот чат.
Потом проверь, что всё работает, и перечисли, что сделано.
```

Нужны Claude Code 2.1.335 или новее и Python 3.10 или новее. После установки перезапусти Claude Code и напиши в проекте `/projectale on`. Чтобы обновить, выполни в терминале `claude plugin update projectale@projectale` и перезапусти ещё раз.

Если ты уже работаешь в этом проекте, он сразу предложит разобрать несколько последних сессий, чтобы дашборд не был пустым в первый же день. Первый вопрос появится, когда Claude поправит код в этой папке. Клавиши и команды описаны в разделе [Внутри Claude Code](docs/claude-code.ru.md), а если плагин не нужен, есть [команды для терминала](docs/terminal.ru.md).

## Твои данные

Нам ничего не отправляется. Тут нет ни сервера, ни аккаунта, ни аналитики. Отчёты, вопросы и ответы лежат у тебя в `~/.projectale/`, и читать их можешь только ты.

Работу ИИ делает твой же Claude Code, на твоих лимитах и только в проектах, где ты это разрешаешь. Промпты и [практики](projectale/techniques.json) — обычные файлы, их можно открыть и прочитать. Код открыт, лицензия MIT.

## Разработка и поддержка

```bash
python -m unittest discover -s tests
claude plugin test .
```

Все руководства и [схема того, как всё устроено](docs/README.ru.md#как-всё-устроено) — в [оглавлении документации](docs/README.ru.md), карта кода — в [разработке](docs/development.ru.md), а что именно читает Claude — в разделе [Твои данные](docs/privacy.ru.md).

Projectale пока ранняя версия, так что если что-то сломалось или есть идея, напиши в [GitHub Issues](https://github.com/Anime5hka/projectale/issues). И мне правда интересно, чему он тебя научил.
