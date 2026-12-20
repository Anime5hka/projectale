# Terminal commands

[Русский](terminal.ru.md) · [Documentation](README.md)

Without the plugin, install with pip:

```
python -m pip install --upgrade https://github.com/Anime5hka/projectale/archive/main.zip
```

Or paste this into Claude Code and let it install: *Install Projectale. Read https://raw.githubusercontent.com/Anime5hka/projectale/main/INSTALL.md and follow it.*

`python -m projectale` in your project folder opens the dashboard (Ctrl+C stops it).

```
python -m projectale analyze      # review the latest session (--last 3, --again, --project <folder>)
python -m projectale quiz         # questions in the terminal
python -m projectale rate         # mark findings right or wrong
python -m projectale feedback     # send a comment to the authors (also a link at the bottom of the dashboard)
python -m projectale menu         # all of the above as a menu
python -m projectale projects     # folders that have sessions
```

- The interface is in English or Russian, following your system. Set `PROJECTALE_LANG=en` or `ru` to choose.
- If your Python scripts folder is on PATH, you can type `projectale` instead of `python -m projectale`.
