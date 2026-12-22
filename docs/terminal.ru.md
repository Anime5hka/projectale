# Команды для терминала

[English](terminal.md) · [Документация](README.ru.md)

Если плагин не нужен, ставь через pip:

```
python -m pip install --upgrade https://github.com/Anime5hka/projectale/archive/main.zip
```

Или вставь это в Claude Code, и он установит сам: *Установи Projectale. Прочитай https://raw.githubusercontent.com/Anime5hka/projectale/main/INSTALL.md и выполни.*

Запусти `python -m projectale` в папке проекта, и откроется дашборд (Ctrl+C его останавливает).

```
python -m projectale analyze      # разобрать последнюю сессию (--last 3, --again, --project <папка>)
python -m projectale quiz         # вопросы в терминале
python -m projectale rate         # отметить, верны ли замечания
python -m projectale feedback     # открыть заполненный issue на GitHub для авторов, отправка за тобой
python -m projectale menu         # всё это в виде меню
python -m projectale projects     # папки, где есть сессии
```

Интерфейс говорит на языке системы, русском или английском. Чтобы выбрать вручную, задай `PROJECTALE_LANG=ru` или `en`.

Если папка скриптов Python есть в PATH, хватит просто `projectale` вместо `python -m projectale`.
