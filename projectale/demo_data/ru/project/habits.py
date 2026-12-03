#!/usr/bin/env python3
"""Простой трекер привычек. Данные лежат в habits.json рядом со скриптом.

python3 habits.py         - меню
python3 habits.py remind  - напомнить о невыполненном (для cron)
"""
import csv
import json
import os
import shutil
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

DATA_FILE = Path(__file__).with_name("habits.json")
CSV_FILE = Path(__file__).with_name("habits.csv")


def load():
    # {"название привычки": ["2026-12-03", ...]}
    if not DATA_FILE.exists():
        return {}
    return json.loads(DATA_FILE.read_text(encoding="utf-8"))


def save(habits):
    # пишем через временный файл, чтобы сбой не испортил данные
    tmp = DATA_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(habits, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(DATA_FILE)


def streak(days, today):
    """Сколько дней подряд. Пока сегодня не кончилось, вчерашняя серия не сгорает."""
    done = set(days)
    day = today if today.isoformat() in done else today - timedelta(days=1)
    count = 0
    while day.isoformat() in done:
        count += 1
        day -= timedelta(days=1)
    return count


def paint(text, code):
    # цвета только в настоящем терминале и если не задан NO_COLOR
    if not sys.stdout.isatty() or "NO_COLOR" in os.environ:
        return text
    return f"\033[{code}m{text}\033[0m"


def show(habits):
    today = date.today()
    line = paint("  " + "─" * 44, "2")
    print("\n" + paint(f"  Мои привычки · {today:%d.%m.%Y}", "1;36"))
    print(line)
    if not habits:
        print("  Привычек пока нет.")
        return
    width = max(len(name) for name in habits)
    done_count = 0
    for number, (name, days) in enumerate(habits.items(), 1):
        done = today.isoformat() in days
        done_count += done
        mark = paint("✔", "32") if done else paint("·", "2")
        run = streak(days, today)
        fire = "🔥" if run else "  "
        series = paint(f"подряд: {run:>3}", "1;33" if run else "2")
        total = paint(f"всего: {len(days)}", "2")
        print(f"  {number:>2}. {mark} {name:<{width}}  {fire} {series}   {total}")
    print(line)
    print(f"  Сегодня выполнено: {done_count} из {len(habits)}")


def add(habits, name):
    name = name.strip()
    if not name or name in habits:
        return False
    habits[name] = []
    return True


def find(habits, number):
    """Название привычки по номеру из списка или None, если номер неверный."""
    names = list(habits)
    if not number.isdecimal() or not 1 <= int(number) <= len(names):
        return None
    return names[int(number) - 1]


def mark_done(habits, number):
    """Отмечает привычку по номеру из списка. False, если номер неверный."""
    name = find(habits, number)
    if name is None:
        return False
    days = habits[name]
    today = date.today().isoformat()
    if today not in days:
        days.append(today)
    return True


def rename(habits, old, new):
    """Меняет название, сохраняя историю и место в списке."""
    new = new.strip()
    if not new or (new != old and new in habits):
        return False
    items = [(new if name == old else name, days) for name, days in habits.items()]
    habits.clear()
    habits.update(items)
    return True


def week_stats(habits, today):
    """За последние 7 дней, включая сегодня: (дни, {название: [True/False, ...]})."""
    week = [today - timedelta(days=back) for back in range(6, -1, -1)]
    return week, {
        name: [day.isoformat() in done for day in week]
        for name, done in habits.items()
    }


def show_week(habits):
    if not habits:
        print("Привычек пока нет.")
        return
    week, stats = week_stats(habits, date.today())
    width = max(len(name) for name in habits)
    print(f"\n  Неделя {week[0]:%d.%m} – {week[-1]:%d.%m}")
    day_names = ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")
    header = " ".join(day_names[day.weekday()] for day in week)
    print(f"  {'':<{width}}  {header}")
    for name, marks in stats.items():
        cells = " ".join("✔ " if done else "· " for done in marks)
        print(f"  {name:<{width}}  {cells} {sum(marks)}/7 ({sum(marks) / 7:.0%})")
    total = sum(sum(marks) for marks in stats.values())
    print(f"  Всего за неделю: {total} из {len(habits) * 7} ({total / (len(habits) * 7):.0%})")


def export_csv(habits, path):
    # utf-8-sig, чтобы Excel правильно открыл кириллицу
    with open(path, "w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["привычка", "дата"])
        for name, days in habits.items():
            # у привычки без отметок дата пустая, чтобы она не пропала из файла
            for day in sorted(days) or [""]:
                writer.writerow([name, day])


def remind(habits):
    today = date.today().isoformat()
    left = [name for name, days in habits.items() if today not in days]
    if not left:
        return
    text = "Ещё не отмечено сегодня: " + ", ".join(left)
    print(text)
    # всплывающее уведомление, если в системе есть notify-send
    if shutil.which("notify-send"):
        subprocess.run(["notify-send", "--", "Привычки", text], check=False)


def main():
    habits = load()
    if sys.argv[1:] == ["remind"]:
        remind(habits)
        return
    while True:
        show(habits)
        print("\n1 - добавить привычку, 2 - отметить выполненной, 3 - переименовать")
        print("4 - удалить, 5 - статистика за неделю, 6 - экспорт в CSV, 0 - выход")
        choice = input("> ").strip()
        if choice == "0":
            break
        elif choice == "1":
            if add(habits, input("Название: ")):
                save(habits)
            else:
                print("Пустое название или такая привычка уже есть.")
        elif choice == "2":
            if mark_done(habits, input("Номер привычки: ").strip()):
                save(habits)
            else:
                print("Нет привычки с таким номером.")
        elif choice == "3":
            old = find(habits, input("Номер привычки: ").strip())
            if old is None:
                print("Нет привычки с таким номером.")
            elif rename(habits, old, input("Новое название: ")):
                save(habits)
            else:
                print("Пустое название или такая привычка уже есть.")
        elif choice == "4":
            name = find(habits, input("Номер привычки: ").strip())
            if name is None:
                print("Нет привычки с таким номером.")
            elif input(f"Удалить «{name}» вместе с историей? (д/н): ").strip().lower() == "д":
                del habits[name]
                save(habits)
            else:
                print("Не удаляю.")
        elif choice == "5":
            show_week(habits)
            input("\nEnter - вернуться в меню")
        elif choice == "6":
            try:
                export_csv(habits, CSV_FILE)
                print(f"Сохранено: {CSV_FILE}")
            except OSError as error:
                print(f"Не удалось сохранить CSV: {error}")
        else:
            print("Введите число от 0 до 6.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print()
