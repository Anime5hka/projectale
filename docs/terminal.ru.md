# Команды для терминала

[English](terminal.md) · [Документация](README.ru.md)

Без плагина ставь через pip:

```
python -m pip install --upgrade https://github.com/Anime5hka/projectale/archive/main.zip
```

Или вставь это в Claude Code, и он установит сам: *Установи Projectale. Прочитай https://raw.githubusercontent.com/Anime5hka/projectale/main/INSTALL.md и выполни.*

`python -m projectale` в папке проекта открывает дашборд (Ctrl+C останавливает).

```
python -m projectale analyze      # разобрать последнюю сессию (--last 3, --again, --project <папка>)
python -m projectale quiz         # вопросы в терминале
python -m projectale rate         # отметить, верны ли замечания
python -m projectale feedback     # открыть заполненный issue на GitHub для авторов; отправляешь ты сам
python -m projectale menu         # всё это в виде меню
python -m projectale projects     # папки, где есть сессии
```

- Интерфейс на русском или английском, по языку системы. Выбрать вручную: `PROJECTALE_LANG=ru` или `en`.
- Если папка скриптов Python есть в PATH, можно писать `projectale` вместо `python -m projectale`.
