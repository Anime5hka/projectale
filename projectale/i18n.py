"""Interface language: English or Russian. Text written by the model is already in the
person's language.

The language comes from PROJECTALE_LANG (en or ru), otherwise from the system settings.
"""
import locale
import os


def detect() -> str:
    for value in (os.environ.get("PROJECTALE_LANG"), locale.getlocale()[0], os.environ.get("LANG")):
        if value:
            return "ru" if value.lower().startswith(("ru", "russian")) else "en"
    return "en"


LANG = detect()

# key: (English, Russian)
STRINGS = {
    # menu
    "tagline": ("A coach for building software with AI",
                "Тренер для тех, кто делает программы с ИИ"),
    "folder": ("Folder: {name}", "Папка: {name}"),
    "no_sessions_here": ("This folder has no Claude Code sessions.",
                         "В этой папке нет сессий Claude Code."),
    "pick_folder": ("Choose a project", "Выбери проект"),
    "pick_folder_hint": ("Number of the folder (Enter = cancel)", "Номер папки (Enter — отмена)"),
    "no_projects": ("No Claude Code sessions were found on "
                    "this computer. Work in Claude Code first.",
                    "На этом компьютере нет сессий Claude Code. Сначала поработай в Claude Code."),
    "todo_new": ("Review {count}", "Разобрать {count}"),
    "todo_due": ("Repeat questions you missed: {count}", "Повторить вопросы с ошибкой: {count}"),
    "todo_quiz": ("Answer 3 questions about your code", "Ответить на 3 вопроса по своему коду"),
    "menu_open": ("Open the dashboard", "Открыть дашборд"),
    "menu_there": ("there: {todo}", "там: {todo}"),
    "menu_analyze": ("Review sessions", "Разобрать сессии"),
    "menu_quiz": ("Questions about your code", "Вопросы по твоему коду"),
    "menu_rate": ("Say if findings were right", "Отметить, верны ли замечания"),
    "menu_feedback": ("Comment or send ratings to the authors", "Отзыв или оценки авторам"),
    "menu_folder": ("Another project folder", "Другая папка проекта"),
    "menu_hint_enter": ("Enter, or choose a number (q = quit)", "Enter или номер (q — выход)"),
    "menu_wrong": ("Type a number from 1 to {count}, or q.", "Введи номер от 1 до {count} или q."),
    # analyze
    "no_sessions_for": ("No Claude Code sessions for {project} "
                        "yet. Work on it with Claude Code first.\n"
                        "The dashboard (/projectale in Claude Code) "
                        "shows every folder that has sessions.",
                        "Для {project} ещё нет сессий Claude Code. "
                        "Сначала поработай в нём с Claude Code.\n"
                        "Дашборд (/projectale в Claude Code) "
                        "показывает все папки, где есть сессии."),
    "session_of": ("Session {number} of {count}", "Сессия {number} из {count}"),
    "reading_session": ("Reading the session, usually 1-2 minutes",
                        "Читаю сессию, обычно 1–2 минуты"),
    "already_analyzed": ("Already reviewed, nothing new in it. The "
                         "saved report (to redo it: analyze --again):",
                         "Уже разобрана, нового в ней нет. "
                         "Сохранённый отчёт (заново: analyze --again):"),
    "nothing_to_improve": ("No problems found in this session.",
                           "В этой сессии проблем не найдено."),
    "no_mistakes": ("No problems found in this session. Something to try:",
                    "В этой сессии проблем не найдено. Что можно попробовать:"),
    "you_wrote": ("You wrote: ", "Твой запрос: "),
    "next_time": ("Next time", "В следующий раз"),
    "next_time_v1": ("Next time, version 1", "В следующий раз, вариант 1"),
    "or_v2": ("Or version 2", "Или вариант 2"),
    "say_which": ("Say which is better on the session's page in the dashboard",
                  "Какой лучше, можно отметить на странице сессии в дашборде"),
    "idea": ("Idea: ", "Идея: "),
    "after_analyze": ("Progress and full reports are in the dashboard: /projectale in Claude Code",
                      "Прогресс и полные отчёты в дашборде: /projectale в Claude Code"),
    # quiz
    "no_ai_code": ("No code written by the AI was found in this folder's Claude Code sessions.\n"
                   "Questions start once the AI has edited code here (or pass --project <folder>).",
                   "В сессиях Claude Code этой папки нет кода, который написал ИИ.\n"
                   "Вопросы появятся, когда ИИ поправит здесь код (или укажи --project <папка>)."),
    "question_of": ("Question {number} of {count}", "Вопрос {number} из {count}"),
    "asked_again": ("{file}, asked again", "{file}, повтор"),
    "making_question": ("Making a question", "Готовлю вопрос"),
    "choice_hint": ("1, 2 or 3, add g for a guess (2g)   (? = don't know, q = quit)",
                    "1, 2 или 3, добавь п, если наугад (2п)   (? — не знаю, q — выход)"),
    "choice_retry": ("Type 1, 2, 3 (2g for a guess), ? or q",
                     "Введи 1, 2, 3 (2п — наугад), ? или q"),
    "right": ("Right", "Верно"),
    "right_guess": ("Right, though a guess. It comes back soon to make it stick.",
                    "Верно, хоть и наугад. Вопрос скоро вернётся, чтобы закрепить."),
    "not_quite": ("Not quite, and that is fine. It is {number}.",
                  "Не совсем, и это нормально. Правильно: {number}."),
    "from_file": ("From {file}", "Из {file}"),
    "see_again": ("You will see this one again soon.", "Этот вопрос скоро вернётся."),
    "your_answer": ("Your answer (empty to stop)", "Твой ответ (пусто — закончить)"),
    "checking": ("Checking", "Проверяю"),
    "understood": ("Understood", "Понятно"),
    "almost": ("Almost there", "Почти"),
    "not_yet": ("Not yet, here is how it works", "Пока нет, вот как это работает"),
    "right_score": ("Right: {right} of {count}", "Верно: {right} из {count}"),
    # rate
    "finding_of": ("Finding {number} of {count}", "Замечание {number} из {count}"),
    "version": ("Version {number}", "Вариант {number}"),
    "rate_hint": ("Is it right?   y = yes, n = no, s = skip, q = quit",
                  "Замечание верное?   y — да, n — нет, s — пропустить, q — выход"),
    "rate_hint_two": ("Is it right?   1 or 2 = yes, and that "
                      "version is better; y = yes, both alike;\n"
                      "  n = no; s = skip; q = quit",
                      "Замечание верное?   1 или 2 — да, и этот "
                      "вариант лучше; y — да, оба одинаковы;\n"
                      "  n — нет; s — пропустить; q — выход"),
    "rate_retry": ("Type one of: {keys}", "Введи одно из: {keys}"),
    "what_wrong": ("What is wrong with it? (Enter to skip)",
                   "Что в нём не так? (Enter — пропустить)"),
    "rated_score": ("Right: {right} of {count} rated findings.",
                    "Верных: {right} из {count} оценённых замечаний."),
    "nothing_rated": ("Nothing rated yet. If there are no findings, run analyze first.",
                      "Пока ничего не оценено. Если замечаний нет, сначала запусти analyze."),
    "nothing_to_rate": ("Every finding is already rated.", "Все замечания уже оценены."),
    # feedback
    "fb_comment": ("Your comment about Projectale (Enter to skip)",
                   "Твой отзыв о Projectale (Enter — пропустить)"),
    "fb_texts": ("Also include the texts of rated findings? They can quote your prompts. y/N",
                 "Добавить тексты оценённых замечаний? В "
                 "них могут быть цитаты твоих запросов. y/N"),
    "fb_everything": ("This is everything that would be sent", "Вот всё, что будет отправлено"),
    "fb_public": ("It is sent as a GitHub issue: PUBLIC, under your GitHub account. "
                  "Read it for anything private first.",
                  "Это уйдёт как issue на GitHub: ПУБЛИЧНО, от твоего аккаунта. "
                  "Сначала проверь, нет ли там личного."),
    "nav_feedback": ("Send feedback", "Отправить отзыв"),
    "fb_subtitle": ("Tell the authors what works and what "
                    "does not. Nothing is sent from this page.",
                    "Расскажи авторам, что работает, а что нет. "
                    "С этой страницы ничего не отправляется."),
    "fb_comment_label": ("Your comment", "Твой отзыв"),
    "fb_texts_label": ("Also include the texts of rated findings (they can quote your prompts)",
                       "Добавить тексты оценённых замечаний (в "
                       "них могут быть цитаты твоих запросов)"),
    "fb_preview": ("Show what will be sent", "Показать, что уйдёт"),
    "fb_open_page": ("Open GitHub with this text", "Открыть GitHub с этим текстом"),
    "fb_too_long_page": ("The text is too long to fill in: copy "
                         "it from above and paste it on GitHub.",
                         "Текст слишком длинный, чтобы подставить: "
                         "скопируй его отсюда и вставь на GitHub."),
    "fb_open": ("Open GitHub with this text? y/N", "Открыть GitHub с этим текстом? y/N"),
    "fb_not_sent": ("Nothing was sent. The file stays on your computer.",
                    "Ничего не отправлено. Файл остался у тебя на компьютере."),
    "fb_check": ("Check the text on GitHub and press Submit. Until then nothing is published.",
                 "Проверь текст на GitHub и нажми Submit. До этого ничего не публикуется."),
    "fb_too_long": ("The text is too long to fill in. Paste it from {path}",
                    "Текст слишком длинный, чтобы подставить. Вставь его из {path}"),
    # errors from the model
    "consent_title": ("Before Claude reads {name}", "Прежде чем Claude прочитает {name}"),
    "consent_text": (
        "- Nothing is sent to us: Projectale has no servers and no accounts.\n"
        "- Your own Claude Code reads a shortened copy of this project's sessions to "
        "review them. For questions it reads the names of the technologies you use, up to 30 "
        "of your recent prompts and, for some, part of one code file and how the files are "
        "connected. This uses your limits.\n"
        "- Keys, passwords and emails are hidden by patterns first. This can miss things.\n"
        "- Reports stay on your computer in ~/.projectale/. Delete that folder to remove them.\n"
        "Other projects are asked about separately.",
        "- Нам ничего не отправляется: у Projectale нет своих серверов и аккаунтов.\n"
        "- Твой Claude Code читает сокращённую копию сессий этого проекта, чтобы "
        "их разобрать. Для вопросов он читает названия твоих технологий, до 30 твоих "
        "последних запросов, а для части вопросов ещё кусок одного файла и связи между "
        "файлами. Это тратит твои лимиты.\n"
        "- Ключи, пароли и адреса почты сначала скрываются "
        "по шаблонам. Шаблоны могут что-то пропустить.\n"
        "- Отчёты остаются у тебя в ~/.projectale/. Чтобы их удалить, удали эту папку.\n"
        "Про другие проекты спросим отдельно."),
    "consent_ask": ("Allow for this project? y = yes, Enter = no",
                    "Разрешить для этого проекта? y — да, Enter — нет"),
    "consent_declined": ("Nothing was read.", "Ничего не прочитано."),
    "consent_flag": ("To allow it: type /projectale on in Claude Code, or run this in a "
                     "terminal to answer (an agent adds --allow once the person has agreed).",
                     "Чтобы разрешить: напиши /projectale on в Claude Code или запусти это в "
                     "терминале и ответь (агент добавляет --allow, когда человек уже согласился)."),
    "err_missing": ("Claude Code is not installed or not on "
                    "PATH. Install it and log in, then try again.",
                    "Claude Code не установлен или не найден в "
                    "PATH. Установи его, войди и попробуй снова."),
    "err_timeout": ("The model took too long. Check the internet (without it Claude Code "
                    "keeps retrying silently), then try again; a shorter session is faster.",
                    "Модель отвечала слишком долго. Проверь интернет (без него Claude Code молча "
                    "повторяет попытки) и попробуй ещё раз; короткая сессия разбирается быстрее."),
    "err_login": ("Claude Code is not logged in. Run claude in a terminal and type /login.",
                  "В Claude Code не выполнен вход. Запусти claude в терминале и набери /login."),
    "err_limit": ("Your Claude limits are used up for now. Try again when they reset.",
                  "Лимиты Claude пока закончились. Попробуй снова, когда они обновятся."),
    "err_busy": ("Anthropic's servers are busy. Try again in a few minutes.",
                 "Серверы Anthropic перегружены. Попробуй через пару минут."),
    "err_network": ("No connection to Anthropic. Check the internet and try again.",
                    "Нет связи с Anthropic. Проверь интернет и попробуй снова."),
    "err_format": ("The model answered in an unexpected form. Trying again usually helps.",
                   "Модель ответила в неожиданном виде. Обычно помогает попробовать ещё раз."),
    "err_other": ("Claude Code returned an error. Try again; if it repeats, tell "
                  "us with \"Send feedback\" at the bottom of the dashboard.",
                  "Claude Code вернул ошибку. Попробуй ещё раз; если повторится, "
                  "напиши нам через «Отправить отзыв» внизу дашборда."),
    # dashboard (server side)
    "dash_running": ("Dashboard is running", "Дашборд запущен"),
    "dash_no_port": ("Port {port} and the next 9 are busy. "
                     "Close the other dashboard or add --port.",
                     "Порт {port} и ещё 9 следующих заняты. "
                     "Закрой другой дашборд или укажи --port."),
    "dash_stop": ("Ctrl+C to stop", "Ctrl+C — остановить"),
    "dash_more": ("Other commands: projectale --help", "Другие команды: projectale --help"),
    "nav_progress": ("Progress", "Прогресс"),
    "nav_techniques": ("Techniques", "Техники"),
    "nav_quiz": ("Questions", "Вопросы"),
    "nav_knowledge": ("Knowledge", "Знания"),
    "knowledge_subtitle": ("What you know, judged by your answers to "
                           "questions about your code, in every project.",
                           "Что ты знаешь, судя по ответам на "
                           "вопросы о твоём коде, во всех проектах."),
    "knowledge_empty": ("No answers yet. Answer a few on {link}, "
                        "and the concepts they test show up here.",
                        "Ответов пока нет. Ответь на несколько в разделе "
                        "{link}, и темы этих вопросов появятся здесь."),
    "knowledge_how": ("Recent is the share of right answers among the latest five. Known well "
                      "needs right answers at least 3 days apart: one right answer can be luck.",
                      "Недавно — доля верных ответов среди последних пяти. «Знаю хорошо» — верные "
                      "ответы с разницей хотя бы в 3 дня: один верный ответ мог быть случайным."),
    "sure_wrong_title": ("Sure, but wrong", "Уверенно, но неверно"),
    "sure_wrong_how": ("You were sure of these answers, and they were wrong. Such "
                       "gaps are the easiest to miss. They come back for a repeat.",
                       "В этих ответах была уверенность, но они неверны. Такие "
                       "пробелы заметить труднее всего. Они вернутся на повтор."),
    "difficulty_easy": ("easy", "лёгкий"),
    "difficulty_medium": ("medium", "средний"),
    "difficulty_hard": ("hard", "сложный"),
    "profile_broken": ("{file} has a mistake in line {line}, often a missing comma or quote. Fix "
                       "it, or delete the file and Projectale will write a new one.",
                       "В {file} ошибка в строке {line}: часто это пропущенная запятая или кавычка."
                       " Исправь её или удали файл, и Projectale напишет новый."),
    "profile_unreadable": ("Cannot read {file}: {error}",
                           "Не получается прочитать {file}: {error}"),
    "profile_no_technologies": ("{file} has no \"technologies\" list. Add it, or delete the file "
                                "and Projectale will write a new one.",
                                "В {file} нет списка \"technologies\". Добавь его или удали файл, "
                                "и Projectale напишет новый."),
    "profile_bad_level": ("{file}: the level of {name} must be easy, medium or hard.",
                          "{file}: уровень у {name} должен быть easy, medium или hard."),
    "profile_style": ("How to ask you", "Как задавать тебе вопросы"),
    "profile_goal": ("What you want to learn", "Чему ты хочешь научиться"),
    "profile_save": ("Save", "Сохранить"),
    "profile_file": ("Questions are made from this. The same is in {file}.",
                     "По этим данным составляются вопросы. То же самое лежит в файле {file}."),
    "technologies_title": ("Technologies of your projects", "Технологии твоих проектов"),
    "technologies_how": ("How hard the next question will be. Two sure right answers in a row "
                         "make it harder, a miss makes it easier. You can set it yourself too.",
                         "Насколько сложным будет следующий вопрос. Два верных уверенных ответа "
                         "подряд делают вопросы сложнее, ошибка делает их легче. Можно "
                         "поставить и вручную."),
    "col_technology": ("Technology", "Технология"),
    "col_next_question": ("Next question", "Следующий вопрос"),
    "level_weak": ("Worth repeating", "Стоит повторить"),
    "level_learning": ("Learning", "Учу"),
    "level_strong": ("Known well", "Знаю хорошо"),
    "area_other": ("Other", "Другое"),
    "graph_label": ("Concepts around their areas, by how well "
                    "you know them. The table below has the same.",
                    "Темы вокруг своих областей, по тому, как "
                    "хорошо ты их знаешь. То же есть в таблице ниже."),
    "graph_size": ("bigger: more answers", "крупнее — больше ответов"),
    "graph_same_file": ("same area, asked about in the same file",
                        "одна область, спрашивались в одном файле"),
    "concepts_weak_first": ("Concepts, weakest first", "Темы, сначала слабые"),
    "col_concept": ("Concept", "Тема"),
    "col_level": ("Level", "Уровень"),
    "col_answers": ("Answers", "Ответов"),
    "col_recent": ("Recent", "Недавно"),
    "col_last_answer": ("Last answer", "Последний ответ"),
    "col_area": ("Area", "Область"),
    "col_files": ("Files", "Файлы"),
    "unsaid_title": ("What you usually leave unsaid", "Что ты обычно не проговариваешь"),
    "unsaid_how": ("From Claude's \"I'm assuming\" lines in plan mode: what it had to decide "
                   "for you, and in how many tasks. Plans read: {count}.",
                   "По строкам «Предполагаю» в режиме плана: что Claude пришлось решать за тебя "
                   "и в скольких задачах. Планов прочитано: {count}."),
    "unsaid_none": ("Plans read: {count}. In none of them did Claude have to guess what you meant.",
                    "Планов прочитано: {count}. Ни в одном Claude не пришлось додумывать за тебя."),
    "unsaid_off": ("Type /projectale plan on in Claude Code, and this page shows what your tasks "
                   "most often leave unsaid.",
                   "Напиши в Claude Code /projectale plan on, и здесь будет видно, что ты "
                   "чаще всего не проговариваешь в задачах."),
    "unsaid_scope": ("What must stay untouched", "Что трогать нельзя"),
    "unsaid_format": ("The format of the result", "Формат результата"),
    "unsaid_size": ("How much to do", "Сколько делать"),
    "unsaid_check": ("How to check it", "Как проверить"),
    "unsaid_edge": ("What to do with empty or wrong data",
                    "Что делать с пустыми или ошибочными данными"),
    "unsaid_other": ("Other details", "Другие детали"),
    "worth_repeating": ("Worth repeating", "Стоит повторить"),
    "see_knowledge": ("Everything you know", "Все твои знания"),
    "quiz_title": ("Questions about your code", "Вопросы по твоему коду"),
    "quiz_subtitle": ("Three short questions about the code the AI wrote: "
                      "what it relies on and how its parts fit together.",
                      "Три коротких вопроса о коде, который написал "
                      "ИИ: на чём он держится и как связаны его части."),
    "quiz_project": ("Project", "Проект"),
    "quiz_privacy": ("Your Claude Code reads part of one file of this project "
                     "and how its files are connected. It uses your limits.",
                     "Твой Claude Code читает часть одного файла этого проекта "
                     "и связи между его файлами. Это тратит твои лимиты."),
    "quiz_start": ("Start: 3 questions", "Начать: 3 вопроса"),
    "quiz_no_projects": ("No Claude Code sessions were found on this computer.",
                         "На этом компьютере нет сессий Claude Code."),
    "quiz_needs_js": ("Questions need JavaScript. In the terminal: python -m projectale quiz",
                      "Для вопросов нужен JavaScript. В терминале: python -m projectale quiz"),
    "your_progress": ("Your progress", "Твой прогресс"),
    "all_projects": ("All projects", "Все проекты"),
    "chart_label": ("Findings per session, oldest to newest, "
                    "by skill. The list below has the numbers.",
                    "Замечания по сессиям, от старых к новым, "
                    "по навыкам. Числа есть в списке ниже."),
    "no_reports": ("No reports yet", "Отчётов пока нет"),
    "no_reports_text": ("Sessions you can review show up above, with a Review button. "
                        "If there are none, work on a project with Claude Code first.",
                        "Сессии, которые можно разобрать, появятся выше, с кнопкой «Разобрать». "
                        "Если их нет, сначала поработай над проектом с Claude Code."),
    "confirmed": ("findings you confirmed", "замечаний подтверждено"),
    "try_next": ("Try this next", "Попробуй в следующий раз"),
    "from": ("From session", "Из сессии"),
    "sessions": ("Sessions", "Сессии"),
    "techniques": ("Techniques", "Техники"),
    "latest_session": ("Latest session", "В последней сессии"),
    "sessions_ago": ("{count} ago", "{count} назад"),
    "none_flagged": ("No technique has been flagged yet.", "Пока ни одна техника не отмечена."),
    "col_technique": ("Technique", "Техника"),
    "col_times": ("Times flagged", "Сколько раз"),
    "col_last": ("Last flagged", "Последний раз"),
    "exercises": ("Exercises", "Упражнения"),
    "exercises_empty": ("None yet. Open {link}. With the plugin, questions "
                        "also show up in Claude Code while the AI works.",
                        "Пока нет. Открой {link}. С плагином вопросы "
                        "появляются и в Claude Code, пока ИИ работает."),
    "ex_score": ("Understood {good} of {count} on the first try.",
                 "С первого раза понято: {good} из {count}."),
    "ex_repeat": (" Asked again later: right {right} of {count}.",
                  " На повторах: верно {right} из {count}."),
    "verdict_good": ("Understood", "Понятно"),
    "verdict_partial": ("Partly", "Частично"),
    "verdict_guessed": ("Right, a guess", "Верно, наугад"),
    "verdict_missed": ("Not yet", "Пока нет"),
    "your_answer_label": ("Your answer", "Твой ответ"),
    "practices_count": ("{count} from the documentation of Anthropic, OpenAI and Google.",
                        "{count} из документации Anthropic, OpenAI и Google."),
    "example": ("Example", "Пример"),
    "read_source": ("Read the source", "Открыть источник"),
    "source": ("source", "источник"),
    "flagged_times": ("flagged {count}×", "отмечена {count}×"),
    "what_better": ("What could have gone better", "Что можно было сделать лучше"),
    "no_problems": ("No problems found in this session.", "В этой сессии проблем не найдено."),
    "ideas_next": ("Ideas for next time", "Идеи на следующий раз"),
    "you_wrote_label": ("You wrote", "Твой запрос"),
    "you_could_try": ("You could try", "Можно попробовать"),
    "skill_task_setting": ("Task setting", "Постановка задачи"),
    "skill_decomposition": ("Decomposition", "Разбиение на шаги"),
    "skill_verification": ("Verification", "Проверка"),
    "skill_architecture": ("Architecture", "Архитектура"),
}

# Word forms after a number: English (one, many), Russian (1, 2-4, 5+).
COUNTED = {
    "session": (("session", "sessions"), ("сессия", "сессии", "сессий")),
    "new_session": (("new session", "new sessions"),
                    ("новую сессию", "новые сессии", "новых сессий")),
    "finding": (("finding", "findings"), ("замечание", "замечания", "замечаний")),
    "question": (("question", "questions"), ("вопрос", "вопроса", "вопросов")),
    "session_ago": (("session", "sessions"), ("сессию", "сессии", "сессий")),
    "reviewed": (("session reviewed", "sessions reviewed"),
                 ("сессия разобрана", "сессии разобраны", "сессий разобрано")),
    "idea": (("idea", "ideas"), ("идея", "идеи", "идей")),
    "answer": (("answer", "answers"), ("ответ", "ответа", "ответов")),
    "practice": (("practice", "practices"), ("практика", "практики", "практик")),
}


# For prompts that write Russian to the person: their gender is unknown,
# and «ты написал» guesses it.
RU_NO_GENDER = ("The person's gender is unknown: never use a past-tense verb or short adjective "
                "with a gender ending about them (not «ты написал», «ты уверен»); use the present "
                "tense or name the message instead («в запросе „…“ нет…», «ты просишь…»).")


def writes_russian(samples: str) -> bool:
    """More Cyrillic than Latin letters in text the person wrote; prompts to the model name
    Russian only then, since naming it to everyone pulls English answers into Russian now and
    then."""
    cyrillic = sum("а" <= c.lower() <= "я" or c in "ёЁ" for c in samples)
    return cyrillic > sum("a" <= c.lower() <= "z" for c in samples)


# The areas questions are sorted into (exercises.AREAS, plus "Architecture" for questions on the
# project itself). The model names them in English; the Russian interface shows them in Russian.
AREAS_RU = {"Databases": "Базы данных", "Web & HTTP": "Веб и HTTP", "Security": "Безопасность",
            "Testing": "Тестирование", "Frontend": "Фронтенд", "Software design": "Проектирование",
            "Tools": "Инструменты", "Architecture": "Архитектура"}


# The one concept Projectale names itself (exercises.ARCHITECTURE); the others are the model's.
CONCEPTS_RU = {"Project architecture": "Устройство проекта"}


def concept(name: str) -> str:
    return CONCEPTS_RU.get(name, name) if LANG == "ru" else name


def area(name: str) -> str:
    """An area's name in the interface language; unknown areas stay as the model wrote them."""
    return AREAS_RU.get(name, name) if LANG == "ru" else name


def t(key: str, **values) -> str:
    text = STRINGS[key][1 if LANG == "ru" else 0]
    return text.format(**values) if values else text


def word(number: int, key: str) -> str:
    """The word that goes after a number: 'findings', 'замечания'."""
    en, ru = COUNTED[key]
    if LANG != "ru":
        return en[0] if number == 1 else en[1]
    tens, ones = number % 100, number % 10
    return ru[2 if 11 <= tens <= 14 else 0 if ones == 1 else 1 if 2 <= ones <= 4 else 2]


def count(number: int, key: str) -> str:
    """'3 findings', '3 замечания'."""
    return f"{number} {word(number, key)}"
