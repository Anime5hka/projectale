# Команды для терминала

[English](terminal.md) · [Документация](README.ru.md)

Чтобы пользоваться Projectale без плагина, поставь его через pip:

```
python -m pip install --upgrade https://github.com/Anime5hka/projectale/archive/main.zip
```

Или вставь это в Claude Code, и он установит сам: *Установи Projectale. Прочитай https://raw.githubusercontent.com/Anime5hka/projectale/main/SKILL.md и выполни.*

Запусти `python -m projectale` в папке проекта, и откроется дашборд (Ctrl+C его останавливает).

```
python -m projectale analyze      # разобрать последнюю сессию (--last 3, --again, --project <папка>)
python -m projectale quiz         # вопросы в терминале
python -m projectale rate         # отметить, верны ли замечания
python -m projectale feedback     # открыть заполненный issue на GitHub для авторов, отправка за тобой
python -m projectale menu         # всё это в виде меню
python -m projectale projects     # папки, где есть сессии
```

В `quiz` введи цифру от `1` до `4`, чтобы ответить, `5`, чтобы сначала открыть подсказку, и `q`, чтобы выйти. После ошибки или подсказки `п` объясняет ответ проще, а `н` проверяет вопрос, который кажется неверным. За раз приходит 3 вопроса, `--count 5` задаст пять. С `--open` вариантов нет: ты отвечаешь своими словами, а Claude проверяет ответ.

Интерфейс говорит на языке системы, русском или английском. Чтобы выбрать вручную, задай `PROJECTALE_LANG=ru` или `en`.

Если папка скриптов Python есть в PATH, хватит просто `projectale` вместо `python -m projectale`.
