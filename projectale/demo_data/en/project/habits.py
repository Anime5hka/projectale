#!/usr/bin/env python3
"""Small habit tracker. Data is saved in habits.json next to this script."""
import csv
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).with_name("habits.json")


def load():
    """Return {habit name: [ISO dates it was done]}."""
    if not DATA.exists():
        return {}
    return json.loads(DATA.read_text(encoding="utf-8"))


def save(habits):
    # Write to a temp file first so a crash can't leave a half-written file.
    tmp = DATA.with_suffix(".tmp")
    tmp.write_text(json.dumps(habits, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(DATA)


def streak(days, today):
    """Consecutive days done, ending today (or yesterday if not done yet today)."""
    done = set(days)
    day = today if today.isoformat() in done else today - timedelta(days=1)
    count = 0
    while day.isoformat() in done:
        count += 1
        day -= timedelta(days=1)
    return count


def paint(text, code):
    """Color the text, but only in a real terminal and if NO_COLOR isn't set."""
    if sys.stdout.isatty() and not os.environ.get("NO_COLOR"):
        return f"\033[{code}m{text}\033[0m"
    return text


def show(habits, today):
    print("\n" + paint(f"{today:%A, %d %B %Y}", "1;36"))
    if not habits:
        print("No habits yet. Press 'a' to add one.")
        return
    width = max(map(len, habits))
    line = paint("─" * (width + 30), "2")
    print(line)
    done_today = 0
    for number, (name, days) in enumerate(habits.items(), 1):
        done = today.isoformat() in days
        done_today += done
        mark = paint("✔", "32") if done else paint("·", "2")
        count = streak(days, today)
        text = f"{count} {'day' if count == 1 else 'days'} in a row"
        print(f"{number:>2}  {mark}  {name:<{width}}  {paint(text, '33' if count else '2')}")
    print(line)
    print(f"Done today: {done_today} of {len(habits)}")


def pick(habits, number):
    """Return the habit name for a number typed by the user, or None."""
    if number.isdecimal() and 1 <= int(number) <= len(habits):
        return list(habits)[int(number) - 1]
    return None


def show_stats(habits, today):
    """How often each habit was done in the last 7 days, including today."""
    week = [today - timedelta(days=back) for back in range(6, -1, -1)]
    print(f"\nLast 7 days ({week[0]:%d %b} to {today:%d %b})")
    if not habits:
        print("No habits yet.")
        return
    width = max(map(len, habits))
    print(" " * width + "  " + " ".join(f"{day:%a}"[:2] for day in week))
    total = 0
    for name, days in habits.items():
        marks = ["✔" if day.isoformat() in days else "·" for day in week]
        count = marks.count("✔")
        total += count
        print(f"{name:<{width}}  {'  '.join(marks)}   {count}/7")
    print(f"Overall: {total / (7 * len(habits)):.0%}")


def export_csv(habits):
    """Write one row per habit per day done; return the file path."""
    path = DATA.with_suffix(".csv")
    # utf-8-sig so Excel reads non-English names correctly.
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(["habit", "date"])
        for name, days in habits.items():
            writer.writerows([name, day] for day in sorted(days))
    return path


def remind(habits, today):
    """Print what is still not done today; print nothing if all is done."""
    pending = [name for name, days in habits.items() if today.isoformat() not in days]
    if pending:
        print("Still to do today: " + ", ".join(pending))


def main():
    habits = load()
    while True:
        today = date.today()
        show(habits, today)
        print("\nNumber = mark/unmark today")
        choice = input("a = add, r = rename, d = delete, s = stats, e = export, q = quit: ").strip().lower()
        if choice == "q":
            break
        if choice == "a":
            name = input("Habit name: ").strip()
            if not name:
                continue
            if name in habits:
                print("You already have that habit.")
                continue
            habits[name] = []
        elif choice == "r":
            old = pick(habits, input("Number to rename: ").strip())
            if old is None:
                print("No habit with that number.")
                continue
            new = input(f"New name for {old}: ").strip()
            if not new or new == old:
                continue
            if new in habits:
                print("You already have that habit.")
                continue
            # Rebuild the dict so the habit keeps its place in the list.
            habits = {new if name == old else name: days for name, days in habits.items()}
        elif choice == "d":
            name = pick(habits, input("Number to delete: ").strip())
            if name is None:
                print("No habit with that number.")
                continue
            if input(f"Delete {name} and its history? (y/n): ").strip().lower() != "y":
                continue
            del habits[name]
        elif choice == "s":
            show_stats(habits, today)
            continue
        elif choice == "e":
            print(f"Exported to {export_csv(habits)}")
            continue
        elif pick(habits, choice) is not None:
            # The screen may be from before midnight: toggling now would hit the wrong day.
            if date.today() != today:
                print("It's a new day. Check the list and type the number again.")
                continue
            days = habits[pick(habits, choice)]
            key = today.isoformat()
            if key in days:
                days.remove(key)
            else:
                days.append(key)
        else:
            print("Didn't understand that.")
            continue
        save(habits)


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["remind"]:
            remind(load(), date.today())
        else:
            main()
    except (KeyboardInterrupt, EOFError):
        print()
