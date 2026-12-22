# Terminal commands

[Русский](terminal.ru.md) · [Documentation](README.md)

If you'd rather skip the plugin, install with pip:

```
python -m pip install --upgrade https://github.com/Anime5hka/projectale/archive/main.zip
```

Or paste this into Claude Code and let it do the install: *Install Projectale. Read https://raw.githubusercontent.com/Anime5hka/projectale/main/INSTALL.md and follow it.*

Run `python -m projectale` in your project folder and the dashboard opens (Ctrl+C stops it).

```
python -m projectale analyze      # review the latest session (--last 3, --again, --project <folder>)
python -m projectale quiz         # questions in the terminal
python -m projectale rate         # mark findings right or wrong
python -m projectale feedback     # open a filled-in GitHub issue for the authors; you press Submit
python -m projectale menu         # all of the above as a menu
python -m projectale projects     # folders that have sessions
```

The interface follows your system language, English or Russian. Set `PROJECTALE_LANG=en` or `ru` if you want to pick.

If your Python scripts folder is on PATH, plain `projectale` works instead of `python -m projectale`.
