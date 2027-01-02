"""Interface language: English or Russian. Text written by the model is already in the
person's language.

The language comes from PROJECTALE_LANG (en or ru), otherwise from the system settings.
"""
import locale
import os
import re


def detect() -> str:
    for value in (os.environ.get("PROJECTALE_LANG"), locale.getlocale()[0], os.environ.get("LANG")):
        if value:
            return "ru" if value.lower().startswith(("ru", "russian")) else "en"
    return "en"


LANG = detect()

# key: (English, Russian)
STRINGS = {
    # menu
    "tagline": ("Understand the code AI writes, give it clearer tasks",
                "Учит понимать код от ИИ и лучше ставить ему задачи"),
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
    "database_failed": ("Projectale can't use its database {path} ({error}). Check that you may "
                        "write to this folder. If the file is damaged, rename it, and Projectale "
                        "will start a new one.",
                        "Projectale не может открыть свою базу {path} ({error}). Проверь, что в "
                        "эту папку можно писать. Если файл повреждён, переименуй его, и Projectale "
                        "создаст новый."),
    "no_database": ("The database did not open", "База не открылась"),
    # analyze
    "no_sessions_for": ("No Claude Code sessions for {project} "
                        "yet. Work on it with Claude Code first.\n"
                        "The dashboard (/projectale in Claude Code) "
                        "shows every folder that has sessions.",
                        "Для {project} ещё нет сессий Claude Code. "
                        "Сначала поработай над ним в Claude Code.\n"
                        "Дашборд (/projectale в Claude Code) "
                        "показывает все папки, где есть сессии."),
    "session_of": ("Session {number} of {count}", "Сессия {number} из {count}"),
    "reading_session": ("Reading the session, usually 1-2 minutes",
                        "Читаю сессию, обычно 1–2 минуты"),
    "already_analyzed": ("Already reviewed, nothing new in it. The "
                         "saved report (to redo it: analyze --again):",
                         "Уже разобрана, нового в ней нет. "
                         "Сохранённый отчёт (заново: analyze --again):"),
    "already_chat": ("Already reviewed, nothing new in it. The saved report:",
                     "Уже разобрана, нового в ней нет. Сохранённый отчёт:"),
    "nothing_to_improve": ("No findings in this session. Looked at: how you set tasks, split them "
                           "into steps, checked the result and chose the architecture.",
                           "Замечаний в этой сессии нет. Что проверялось: постановка задачи, "
                           "разбиение на шаги, проверка результата, выбор архитектуры."),
    "done_well": ("Done well", "Что получилось"),
    "you_wrote": ("You wrote: ", "Твой запрос: "),
    "next_time": ("Next time", "В следующий раз"),
    "next_time_v1": ("Next time, version 1", "В следующий раз, вариант 1"),
    "or_v2": ("Or version 2", "Или вариант 2"),
    "say_which": ("Say which is better on the session's page in the dashboard",
                  "Какой лучше, можно отметить на странице сессии в дашборде"),
    "idea": ("Idea: ", "Идея: "),
    "after_analyze": ("Progress and full reports are in the dashboard: /projectale in Claude Code",
                      "Прогресс и полные отчёты в дашборде: /projectale в Claude Code"),
    "after_chat": ("All reports: /projectale", "Все отчёты: /projectale"),
    # quiz
    "no_ai_code": ("No code written by the AI was found in this folder's Claude Code sessions.\n"
                   "Questions start once the AI has edited code here.",
                   "В сессиях Claude Code этой папки нет кода, который написал ИИ.\n"
                   "Вопросы появятся, когда ИИ поправит здесь код."),
    "other_folder": ("Another folder: --project <folder>", "Другая папка: --project <папка>"),
    "question_of": ("Question {number} of {count}", "Вопрос {number} из {count}"),
    "asked_again": ("again: not known last time", "повтор: в прошлый раз не вышло"),
    "asked_known": ("again: to check you still remember", "повтор: проверка, что помнишь"),
    "making_question": ("Making a question", "Готовлю вопрос"),
    "choice": ("1-{last} to answer   (q = quit)", "1–{last} — ответ   (q — выход)"),
    "choice_hint": ("1-{last} to answer   (5 = hint, q = quit)",
                    "1–{last} — ответ   (5 — подсказка, q — выход)"),
    "hint": ("Hint: {hint}", "Подсказка: {hint}"),
    "right": ("Right", "Верно"),
    "right_hint": ("Right, with the hint. It comes back soon to make it stick.",
                   "Верно, с подсказкой. Вопрос скоро вернётся, чтобы закрепить."),
    "read_more": ("Read: {name}, {url}", "Почитать: {name}, {url}"),
    "go_on": ("Enter = go on", "Enter — дальше"),
    "simpler": ("s = explain it more simply", "п — объясни проще"),
    "doubt": ("w = the question is wrong", "н — вопрос неверный"),
    "doubt_checking": ("Checking the question", "Проверяю вопрос"),
    "doubt_bad": ("The question is wrong. Your answer does not count.",
                  "Вопрос неверный. Ответ не считается."),
    "doubt_good": ("The question is right.", "Вопрос верный."),
    "not_quite": ("Not quite. It is {number}.",
                  "Не совсем. Правильно: {number}."),
    "from_file": ("From {file}", "Из {file}"),
    "new_level": ("New level: {technology}, {level}.", "Новый уровень: {technology}, {level}."),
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
    "fb_subtitle": ("What works and what doesn't? Nothing is sent from this page.",
                    "Что работает, а что нет? С этой страницы ничего не отправляется."),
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
        "review them. For questions it reads the names of the technologies you use, "
        "what you know and mix up in them, a few of your recent prompts "
        "and, for some, part of one code file and how the files are "
        "connected. This uses your limits.\n"
        "- Keys, passwords and emails are hidden by patterns first. This can miss things.\n"
        "- Reports stay on your computer in ~/.projectale/. Delete that folder to remove them.\n"
        "Other projects are asked about separately.",
        "- Нам ничего не отправляется: у Projectale нет своих серверов и аккаунтов.\n"
        "- Твой Claude Code читает сокращённую копию сессий этого проекта, чтобы "
        "их разобрать. Для вопросов он читает названия твоих технологий, что ты "
        "в них знаешь и путаешь, несколько твоих "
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
    "dash_beside": ("It works until you leave this menu", "Работает, пока ты не выйдешь из меню"),
    "dash_more": ("Other commands: {program} --help", "Другие команды: {program} --help"),
    "nav_progress": ("Progress", "Прогресс"),
    "nav_techniques": ("Techniques", "Техники"),
    "nav_quiz": ("Questions", "Вопросы"),
    "nav_knowledge": ("Knowledge", "Знания"),
    "knowledge_subtitle": ("From your answers, across all projects.",
                           "По твоим ответам во всех проектах."),
    "knowledge_empty": ("After your first answers on {link} a map of topics will be here: what you "
                        "know well, what you are learning and what is worth repeating.",
                        "После первых ответов в разделе {link} здесь появится карта тем: что ты "
                        "хорошо знаешь, что учишь и что стоит повторить."),
    "directions_title": ("All topics by direction", "Все темы по направлениям"),
    "directions_how": ("The map shows the topics of your technologies. The whole list has {count}.",
                       "На карте темы твоих технологий. Во всей базе их {count}."),
    "topics_title": ("All topics", "Все темы"),
    "topics_subtitle": ("{count} topics in {subjects} technologies. Choose one to see its topics.",
                        "Тем: {count}, технологий: {subjects}. Выбери технологию, чтобы увидеть её "
                        "темы."),
    "topics_all": ("All directions", "Все направления"),
    "topics_easy": ("Easy", "Лёгкие"),
    "topics_medium": ("Medium", "Средние"),
    "topics_hard": ("Hard", "Сложные"),
    "builds_on": ("Builds on: {names}", "Держится на: {names}"),
    "knowledge_how": ("Recent: right among the last five. Known well: right again 3+ days later.",
                      "Недавно: верные из последних пяти. Знаю хорошо: снова верно через 3+ дня."),
    "sure_wrong_title": ("Wrong without a hint", "Ошибки без подсказки"),
    "sure_wrong_how": ("These will come back. To repeat them now, open {link}.",
                       "Эти вопросы вернутся. Повторить их сейчас можно в разделе {link}."),
    "used_in": ("used in {file}", "используется в {file}"),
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
    "profile_bad_list": ("{file}: \"{field}\" of {name} must be a list of texts in quotes.",
                         "{file}: \"{field}\" у {name} должен быть списком строк в кавычках."),
    "profile_bad_programs": ("{file}: \"programs\" must be a list of names in quotes.",
                             "{file}: \"programs\" — это список названий в кавычках."),
    "programs_title": ("Security programs", "Программы безопасности"),
    "programs_how": ("Code rarely shows them. Tick the ones you use, and questions about them come "
                     "up too.",
                     "По коду их почти не видно. Отметь те, которыми пользуешься, и вопросы "
                     "будут и о них."),
    "profile_save": ("Save", "Сохранить"),
    "profile_file": ("Questions are made from this. File: {file}",
                     "По этому составляются вопросы. Файл: {file}"),
    "technologies_title": ("Technologies of your projects", "Технологии твоих проектов"),
    "technologies_how": ("Two right answers in a row without the hint: harder. A miss: easier. "
                         "Topics: how many you were asked about so far.",
                         "Два верных ответа подряд без подсказки: сложнее. Ошибка: легче. "
                         "Темы: о скольких уже был вопрос."),
    "col_technology": ("Technology", "Технология"),
    "col_topics": ("Topics", "Темы"),
    "topics_done": ("{asked} of {total}", "{asked} из {total}"),
    "topics_known": ("{known} known well", "знаешь хорошо: {known}"),
    "col_knows": ("You know", "Знаешь"),
    "col_gaps": ("Gaps", "Пробелы"),
    "col_next_question": ("Next question", "Следующий вопрос"),
    "level_weak": ("Worth repeating", "Стоит повторить"),
    "level_learning": ("Learning", "Учу"),
    "level_strong": ("Known well", "Знаю хорошо"),
    "area_other": ("Other", "Другое"),
    "map_label": ("Map of concepts by area and by how well you know them. The table below has the "
                  "same.",
                  "Карта тем по областям и по тому, как хорошо ты их знаешь. В таблице ниже то же "
                  "самое."),
    "map_search": ("Find a concept", "Найти тему"),
    "map_none": ("No such concept on the map", "Такой темы на карте нет"),
    "map_found": ("Found: {n}. Press Enter to open", "Найдено: {n}. Нажми Enter, чтобы открыть"),
    "map_line": ("Connected topics", "Связанные темы"),
    "map_in": ("Zoom in", "Приблизить"),
    "map_out": ("Zoom out", "Отдалить"),
    "map_fit": ("Show everything", "Показать всё"),
    "map_full": ("Full screen", "На весь экран"),
    "map_small": ("Exit full screen", "Свернуть"),
    "map_close": ("Close", "Закрыть"),
    "map_near": ("Connected", "Связано"),
    "map_read": ("Read", "Почитать"),
    "level_new": ("Not asked yet", "Ещё не спрашивали"),
    "ahead_title": ("Not asked yet: {count}", "Ещё не спрашивали: {count}"),
    "ahead_how": ("Topics of your technologies, up to one level above yours. New questions come "
                  "from here.",
                  "Темы твоих технологий, не дальше чем на уровень выше твоего. Новые вопросы "
                  "берутся отсюда."),
    "col_topic_level": ("Level", "Уровень"),
    "col_after": ("Builds on", "На чём держится"),
    "concepts_weak_first": ("Concepts, weakest first", "Темы, сначала слабые"),
    "col_concept": ("Concept", "Тема"),
    "col_level": ("Level", "Уровень"),
    "col_answers": ("Answers", "Ответов"),
    "col_recent": ("Recent", "Недавно"),
    "col_last_answer": ("Last answer", "Последний ответ"),
    "col_area": ("Area", "Область"),
    "col_files": ("Files", "Файлы"),
    "unsaid_title": ("What you usually leave unsaid", "Что ты обычно не проговариваешь"),
    "unsaid_how": ("What Claude had to guess, and in how many tasks. Plans read: {count}.",
                   "Что Claude пришлось додумать и в скольких задачах. Планов: {count}."),
    "unsaid_none": ("Plans read: {count}. Claude had nothing to guess.",
                    "Планов: {count}. Додумывать не пришлось."),
    "unsaid_off": ("Type /projectale plan on in Claude Code: before a task, Claude shows what "
                   "it had to guess.",
                   "Напиши /projectale plan on в Claude Code: перед задачей Claude покажет, "
                   "что ему пришлось додумать."),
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
    "quiz_subtitle": ("Three short questions.", "Три коротких вопроса."),
    "quiz_project": ("Project", "Проект"),
    "quiz_privacy": ("Your Claude Code reads part of one file of this project "
                     "and how its files are connected. It uses your limits.",
                     "Твой Claude Code читает часть одного файла этого проекта "
                     "и связи между его файлами. Это тратит твои лимиты."),
    "quiz_start": ("Start: 3 questions", "Начать: 3 вопроса"),
    "quiz_no_projects": ("Short questions about the technologies in your code will be here. There "
                         "are no Claude Code sessions on this computer yet: work on a project with "
                         "Claude, then open this page again.",
                         "Здесь будут короткие вопросы о технологиях в твоём коде. Сессий Claude "
                         "Code на этом компьютере пока нет: поработай с Claude над проектом, а "
                         "потом открой эту страницу снова."),
    "quiz_needs_js": ("Questions need JavaScript. In the terminal: python -m projectale quiz",
                      "Для вопросов нужен JavaScript. В терминале: python -m projectale quiz"),
    "your_progress": ("Your progress", "Твой прогресс"),
    "all_projects": ("All projects", "Все проекты"),
    "chart_label": ("Findings per session, oldest to newest, "
                    "by skill. The list below has the numbers.",
                    "Замечания по сессиям, от старых к новым, "
                    "по навыкам. Числа есть в списке ниже."),
    "no_reports_text": ("No session is reviewed yet. Your sessions with Claude Code show up on "
                        "this page with a Review button.",
                        "Разобранных сессий пока нет. Твои сессии с Claude Code появляются "
                        "на этой странице с кнопкой «Разобрать»."),
    "confirmed": ("findings you confirmed", "замечаний подтверждено"),
    "try_next": ("Try this next", "Попробуй в следующий раз"),
    "from": ("From session", "Из сессии"),
    "sessions": ("Sessions", "Сессии"),
    "techniques": ("Techniques", "Техники"),
    "latest_session": ("Latest session", "В последней сессии"),
    "sessions_ago": ("{count} ago", "{count} назад"),
    "none_flagged": ("No technique has been flagged yet.", "Пока ни одна техника не отмечена."),
    "show_rest": ("{count} more", "Ещё {count}"),
    "exercises": ("Your answers", "Твои ответы"),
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
    "verdict_guessed": ("Right, with the hint", "Верно, с подсказкой"),
    "verdict_missed": ("Missed", "Ошибка"),
    "then_right": (", then right", ", потом верно"),
    "then_missed": (", then missed", ", потом ошибка"),
    "comes_on": ("Comes back on {date}.", "Вернётся {date}."),
    "comes_next": ("Comes back among the next questions.", "Вернётся среди следующих вопросов."),
    "chart_latest": ("The chart shows the {count} latest sessions, the numbers count all.",
                     "На графике последние сессии ({count}), в числах учтены все."),
    "no_findings": ("no findings", "без замечаний"),
    "your_answer_label": ("Your answer", "Твой ответ"),
    "practices_count": ("{count} from the documentation of Anthropic, OpenAI and Google.",
                        "{count} из документации Anthropic, OpenAI и Google."),
    "example": ("Example", "Пример"),
    "read_source": ("Read the source", "Открыть источник"),
    "source": ("source", "источник"),
    "flagged_times": ("flagged {count}×", "отмечена {count}×"),
    "what_better": ("What could have gone better", "Что можно было сделать лучше"),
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


def _is_code(word: str) -> bool:
    """A path, a file name, a call or an error name: not a word the person writes in a language."""
    word = word.strip(".,:;!?()«»\"'…-–—")
    return bool(re.search("[a-zA-Z]", word)
                and re.search(r"[./\\_:=(){}<>\[\]]|(?:Error|Exception|Warning)$", word))


def _prose(text: str) -> str:
    """Without code and lines of a pasted log: they are in English in any language."""
    kept = []
    for line in re.sub(r"```.*?(?:```|\Z)|`[^`\n]*`", " ", text, flags=re.S).splitlines():
        words = line.split()
        plain = [word for word in words if not _is_code(word)]
        if len(plain) == len(words) or re.search("[\u0400-\u04ff]", line):
            kept += plain
    return " ".join(kept)


def writes_russian(samples: str) -> bool:
    """More Cyrillic than Latin letters in text the person wrote; prompts to the model name
    Russian only then, since naming it to everyone pulls English answers into Russian now and
    then. Kazakh and Ukrainian are Cyrillic too, with letters Russian does not have."""
    low = _prose(samples).lower()
    cyrillic = sum("а" <= c <= "я" or c == "ё" for c in low)
    if cyrillic <= sum("a" <= c <= "z" for c in low):
        return False
    words = re.findall(r"[\u0400-\u04ff]+", low)
    foreign = [word for word in words if re.search("[^а-яё]", word)]
    # A name or two (Қазақстан, Әсел) leaves a text Russian. Ukrainian has fewer such words than
    # Kazakh, but never these Russian letters.
    ukrainian = re.search("[іїєґ]", low) and not re.search("[ыэъё]", low)
    return not ukrainian and len(foreign) * 3 < len(words)


# The areas questions are sorted into (exercises.AREAS, plus "Architecture" for questions on the
# project itself). The model names them in English; the Russian interface shows them in Russian.
AREAS_RU = {"Databases": "Базы данных", "Web & HTTP": "Веб и HTTP", "Security": "Безопасность",
            "Testing": "Тестирование", "Frontend": "Фронтенд", "Software design": "Проектирование",
            "Tools": "Инструменты", "Architecture": "Архитектура",
            "System design": "Системный дизайн", "Data & ML": "Данные и ML",
            "Hardware": "Железо", "Blockchain": "Блокчейн"}


# The one concept Projectale names itself (exercises.ARCHITECTURE); the others are the model's.
CONCEPTS_RU = {"Project architecture": "Устройство проекта"}


def concept(name: str) -> str:
    return CONCEPTS_RU.get(name, name) if LANG == "ru" else name


# Some technologies are subjects rather than names of products; the rest read the same in Russian.
TECHNOLOGIES_RU = {"System design": "Системный дизайн", "Web security": "Веб-безопасность",
                   "Vector databases": "Векторные базы", "Chrome extensions": "Расширения Chrome"}
# Names only the list of topics has (sources.json): no question is asked under them.
SUBJECTS_RU = {"Testing": "Тестирование", "Machine learning": "Машинное обучение",
               "Telegram bots": "Telegram-боты", "Vector search": "Векторный поиск",
               "LLM APIs": "API моделей"}


def technology(name: str) -> str:
    return (TECHNOLOGIES_RU | SUBJECTS_RU).get(name, name) if LANG == "ru" else name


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
