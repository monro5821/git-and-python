"""Задача 1. Расписание поездов: минимальное количество платформ."""

import heapq
import re
import sys

DAY = 24 * 60
MAX_STAY = 2 * 60

TIME_RE = re.compile(r"^(\d{1,2}):(\d{2})$")
REST_RE = re.compile(r"\s*прибытие\s+(\S+)\s*,\s*отправление\s+(\S+)\s*$", re.IGNORECASE)


class InputError(Exception):
    pass


def parse_time(token, number):
    """Разобрать время ЧЧ:ММ; None, если формат или диапазон неверны."""
    match = TIME_RE.match(token)
    if not match:
        return None
    hours, minutes = int(match.group(1)), int(match.group(2))
    if hours > 24 or minutes > 59 or (hours == 24 and minutes != 0):
        return None
    return hours * 60 + minutes


def parse_schedule(text):
    """Разобрать расписание; вернуть список (имя, прибытие, отправление)."""
    trains = []
    seen = set()
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip().lstrip("﻿")
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            raise InputError(f"строка {number}: нет двоеточия после названия поезда")
        name, rest = line.split(":", 1)
        name = name.strip()
        if not name:
            raise InputError(f"строка {number}: пустое название поезда")
        match = REST_RE.match(rest)
        if not match:
            raise InputError(f"строка {number}: ожидалось «прибытие ЧЧ:ММ, отправление ЧЧ:ММ»")
        arr_text, dep_text = match.group(1), match.group(2)
        arr = parse_time(arr_text, number)
        if arr is None or arr >= DAY:
            raise InputError(f"строка {number}: некорректное время прибытия «{arr_text}»")
        dep = parse_time(dep_text, number)
        if dep is None:
            raise InputError(f"строка {number}: некорректное время отправления «{dep_text}»")
        if name in seen:
            raise InputError(f"поезд «{name}» встречается в расписании дважды")
        seen.add(name)
        effective_dep = dep if dep > arr else dep + DAY
        stay = effective_dep - arr
        if stay == 0:
            raise InputError(f"поезд «{name}»: прибытие и отправление совпадают")
        if stay > MAX_STAY:
            raise InputError(f"поезд «{name}» стоит на платформе дольше 2 часов")
        trains.append((arr, dep, name))
    return trains


def assign_platforms(trains):
    """Жадное распределение: свободная платформа с наименьшим номером."""
    order = sorted(range(len(trains)), key=lambda i: (trains[i][0], i))
    busy = []  # (время освобождения, номер платформы)
    free = []  # номера свободных платформ
    platforms = []  # платформа -> список индексов поездов
    for i in order:
        arr, dep, _ = trains[i]
        while busy and busy[0][0] <= arr:
            heapq.heappush(free, heapq.heappop(busy)[1])
        number = heapq.heappop(free) if free else len(platforms)
        if number == len(platforms):
            platforms.append([])
        platforms[number].append(i)
        effective_dep = dep if dep > arr else dep + DAY
        heapq.heappush(busy, (effective_dep, number))
    return platforms


def fmt(minutes):
    if minutes == DAY:
        return "24:00"
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def report(trains, platforms):
    lines = [f"Минимальное количество платформ: {len(platforms)}"]
    if platforms:
        lines.append("")
        lines.append("Распределение по платформам:")
        for number, platform in enumerate(platforms, 1):
            items = ", ".join(
                f"{trains[i][2]} ({fmt(trains[i][0])}–{fmt(trains[i][1])})" for i in platform
            )
            lines.append(f"  Платформа {number}: {items}")
    return "\n".join(lines)


def main():
    if len(sys.argv) > 2:
        print("Ошибка: слишком много аргументов; запуск: python trains.py [schedule.txt]",
              file=sys.stderr)
        sys.exit(2)
    if len(sys.argv) == 2:
        try:
            with open(sys.argv[1], encoding="utf-8-sig") as file:
                text = file.read()
        except OSError:
            print(f"Ошибка: не удаётся открыть файл «{sys.argv[1]}»", file=sys.stderr)
            sys.exit(1)
    else:
        text = sys.stdin.read()
    try:
        trains = parse_schedule(text)
    except InputError as problem:
        print(f"Ошибка: {problem}", file=sys.stderr)
        sys.exit(1)
    print(report(trains, assign_platforms(trains)))


if __name__ == "__main__":
    main()
