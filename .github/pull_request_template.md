<!--
One problem per pull request. New features and changes to what the questions or reviews teach: open an idea first.
Один pull request решает одну проблему. Новые функции и изменения в том, чему учат вопросы и разборы: сначала открой идею.
-->

## What changed / Что изменилось

<!-- The problem, a link to the issue if there is one, and why this fixes it. / Проблема, ссылка на issue, если есть, и почему это её исправляет. -->

## How it was checked / Как проверено

- [ ] `python -m unittest discover -s tests`
- [ ] `claude plugin test .`

<!-- If Claude reads something new: real model or mocked answers? What was not tested? / Если Claude читает что-то новое: настоящая модель или подставные ответы? Что не проверено? -->

## Checklist / Проверь

- [ ] A test for each fix / Тест на каждое исправление
- [ ] New texts in English and Russian; Russian speaks as «ты»; no emoji / Новые тексты на английском и русском; по-русски на «ты»; без эмодзи
- [ ] `README.md` and `docs/*.md` changed together with their `.ru.md` twins / `README.md` и `docs/*.md` изменены вместе с `.ru.md`
- [ ] No new dependencies / Без новых зависимостей
- [ ] If what is read or sent changed, `docs/privacy.md` says so / Если изменилось, что читается или отправляется, это есть в `docs/privacy.md`
