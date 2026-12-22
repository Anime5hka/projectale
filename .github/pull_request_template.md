<!--
Thanks for the PR. Please keep it to one problem. If it adds a feature or changes what the questions or reviews teach, open an idea first so we can talk it over.
Спасибо за PR. Пожалуйста, решай в нём одну проблему. Если это новая функция или изменение того, чему учат вопросы и разборы, сначала открой идею, чтобы это обсудить.
-->

## What changed / Что изменилось

<!--
What was wrong and why this fixes it. Link the issue if there is one.
Что было не так и почему это исправляет проблему. Если есть issue, дай ссылку.
-->

## How it was checked / Как проверено

- [ ] `python -m unittest discover -s tests`
- [ ] `claude plugin test .`

<!--
If Claude reads something new, say whether you tried it with the real model or with mocked answers. And mention anything you didn't test.
Если Claude теперь читает что-то новое, напиши, на чём это проверено: на настоящей модели или на подставных ответах. И что осталось непроверенным.
-->

## Before you send it / Перед отправкой

- [ ] Each fix has a test / У каждого исправления есть тест
- [ ] New texts are in English and Russian, Russian uses «ты», no emoji / Новые тексты есть на английском и русском, по-русски на «ты», без эмодзи
- [ ] If you changed `README.md` or a file in `docs/`, its `.ru.md` twin says the same thing / Если менялся `README.md` или файл в `docs/`, его `.ru.md`-пара говорит то же самое
- [ ] No new dependencies / Новых зависимостей нет
- [ ] If what Projectale reads or sends changed, `docs/privacy.md` says so / Если изменилось то, что Projectale читает или отправляет, это написано в `docs/privacy.md`
