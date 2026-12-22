# Документация Projectale

[English](README.md)

- [Внутри Claude Code](claude-code.ru.md): вопросы над строкой ввода, клавиши, команды `/projectale`, как Claude тебя понял.
- [Вопросы и уровни](questions.ru.md): о чём спрашивает, когда вопрос возвращается, что значит «Знаю хорошо».
- [Твои данные](privacy.ru.md): что где хранится, что читает Claude, как скрываются секреты.
- [Команды для терминала](terminal.ru.md): установка через pip и работа с Projectale без плагина.
- [Разработка](development.ru.md): тесты и карта кода.
- [Инструкция по установке для ИИ-агентов](../INSTALL.md): вставь ссылку в Claude Code, и он установит сам.
- [Навык для агентов](../SKILL.md): как ИИ-агент ставит тебе Projectale, пользуется им и разбирается с проблемами (на английском).
- [Список изменений](../CHANGELOG.md): что поменялось в каждой версии (на английском).

## Как всё устроено

Сам Projectale работает у тебя на компьютере. До модели текст доходит через твой же Claude Code, уже с замаскированными секретами и только из проектов, которые ты разрешаешь.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/architecture-dark.ru.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/architecture-light.ru.svg">
  <img src="assets/architecture-light.ru.svg" alt="Логи сессий попадают в Projectale, он скрывает секреты и отдаёт только разрешённые проекты твоему Claude Code (claude -p). Тот разбирает сессии по 123 практикам и пишет вопросы; результаты хранятся в ~/.projectale и видны в Claude Code и в дашборде." width="800">
</picture>
