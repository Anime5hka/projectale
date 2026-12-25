# Terminal commands

[Русский](terminal.ru.md) · [Documentation](README.md)

To use Projectale without the plugin, install it with pip:

```
python -m pip install --upgrade https://github.com/Anime5hka/projectale/archive/main.zip
```

Or paste this into Claude Code, and it installs Projectale itself: *Install Projectale. Read https://raw.githubusercontent.com/Anime5hka/projectale/main/INSTALL.md and follow it.*

Run `python -m projectale` in your project folder to open the dashboard. Ctrl+C stops it.

```
python -m projectale analyze      # review the latest session (--last 3, --again, --project <folder>)
python -m projectale quiz         # questions in the terminal
python -m projectale rate         # mark findings right or wrong
python -m projectale feedback     # open a filled-in GitHub issue for the authors; you press Submit
python -m projectale menu         # all of the above as a menu
python -m projectale projects     # folders that have sessions
```

In `quiz`, type `1`, `2` or `3` to answer, `2g` to answer 2 as a guess, `?` for "don't know" and `q` to quit. After a miss you get a hint and a second try, then `s` explains the answer more simply.

The interface follows your system language, English or Russian. Set `PROJECTALE_LANG=en` or `ru` to choose yourself.

If your Python scripts folder is on PATH, plain `projectale` works instead of `python -m projectale`.
