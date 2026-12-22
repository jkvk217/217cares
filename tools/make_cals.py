"""Generate one .ics file per pantry service, so anyone can add a service to
their phone calendar without an account or a backend.

Run from the project root after editing data/pantries.json:
    python3 tools/make_cals.py
"""

import datetime
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "pantries.json")
OUT = os.path.join(ROOT, "cal")

DAY_CODES = ["SU", "MO", "TU", "WE", "TH", "FR", "SA"]


def occurs(service, day):
    wd = (day.weekday() + 1) % 7  # Python: Monday=0 → ICS-style Sunday=0
    if service.get("daily"):
        return True
    if service.get("weekly"):
        return wd in service["weekly"]
    if service.get("monthly"):
        rule = service["monthly"]
        if rule["weekday"] != wd:
            return False
        # Which occurrence of this weekday is it? (1st, 2nd … or last)
        same_day = [d for d in range(1, day.day + 1)
                    if datetime.date(day.year, day.month, d).weekday() == day.weekday()]
        index = len(same_day)
        total = [d for d in range(1, 32)
                 if is_valid(day.year, day.month, d)
                 and datetime.date(day.year, day.month, d).weekday() == day.weekday()]
        allowed = list(rule["nth"])
        if -1 in allowed and index == len(total):
            return True
        return index in allowed
    return False


def is_valid(year, month, day):
    try:
        datetime.date(year, month, day)
        return True
    except ValueError:
        return False


def next_date(service, start):
    for offset in range(370):
        day = start + datetime.timedelta(days=offset)
        if occurs(service, day):
            return day
    return start


def rrule(service):
    if service.get("daily"):
        return "FREQ=DAILY"
    if service.get("weekly"):
        return "FREQ=WEEKLY;BYDAY=" + ",".join(DAY_CODES[d] for d in sorted(service["weekly"]))
    if service.get("monthly"):
        code = DAY_CODES[service["monthly"]["weekday"]]
        nth = [n for n in service["monthly"]["nth"] if n != -1]
        parts = [str(n) + code for n in sorted(nth)]
        if -1 in service["monthly"]["nth"]:
            parts.append("-1" + code)
        return "FREQ=MONTHLY;BYDAY=" + ",".join(parts)
    return ""


def add_hour(time_text):
    hours, minutes = [int(x) for x in time_text.split(":")]
    hours = (hours + 1) % 24
    return "%02d:%02d" % (hours, minutes)


def stamp(date, time_text):
    hours, minutes = [int(x) for x in time_text.split(":")]
    return "%04d%02d%02dT%02d%02d00" % (date.year, date.month, date.day, hours, minutes)


def fold(line):
    if len(line) <= 73:
        return [line]
    out = [line[:73]]
    rest = line[73:]
    while rest:
        out.append(" " + rest[:72])
        rest = rest[72:]
    return out


def escape(text):
    return (text.replace("\\", "\\\\").replace(";", "\\;")
            .replace(",", "\\,").replace("\n", "\\n"))


def main():
    with open(DATA, encoding="utf-8") as handle:
        data = json.load(handle)

    today = datetime.date.today()
    made = 0
    os.makedirs(OUT, exist_ok=True)

    for pantry in data["pantries"]:
        for index, service in enumerate(pantry["services"]):
            rule = rrule(service)
            if not rule:
                continue

            start_day = next_date(service, today)
            end_time = service.get("end") or add_hour(service["start"])
            summary = "%s — %s" % (pantry["name"], service["title"])
            details = "%s · %s–%s" % (pantry.get("address", ""),
                                      schedule_human(service), end_time)
            description = "Hours from Illinois Help Network, Food Pantries of Springfield IL. " + \
                          "Times are Central (Springfield). " + \
                          " ".join(pantry.get("notes", []))

            lines = [
                "BEGIN:VCALENDAR",
                "VERSION:2.0",
                "PRODID:-//Illinois Help Network//Food Pantries of Springfield IL//EN",
                "CALSCALE:GREGORIAN",
                "METHOD:PUBLISH",
                "BEGIN:VEVENT",
                "UID:%s-%d@217cares" % (pantry["id"], index),
                "DTSTAMP:%sZ" % datetime.datetime.utcnow().strftime("%Y%m%dT%H%M%S"),
                "DTSTART:%s" % stamp(start_day, service["start"]),
                "DTEND:%s" % stamp(start_day, end_time),
                "RRULE:%s" % rule,
                "SUMMARY:%s" % escape(summary),
                "LOCATION:%s" % escape(pantry.get("address", "")),
                "DESCRIPTION:%s" % escape(description.strip()),
                "END:VEVENT",
                "END:VCALENDAR",
            ]

            body = "\r\n".join(part for line in lines for part in fold(line)) + "\r\n"
            name = "%s-%d.ics" % (pantry["id"], index)
            with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="") as handle:
                handle.write(body)
            made += 1

    print("wrote %d calendar files to cal/" % made)


def schedule_human(service):
    """Short human label used in the event description."""
    names = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
    if service.get("daily"):
        return "Every day"
    if service.get("weekly"):
        return ", ".join(names[d] for d in sorted(service["weekly"]))
    if service.get("monthly"):
        codes = {1: "1st", 2: "2nd", 3: "3rd", 4: "4th", -1: "Last"}
        nth = [codes.get(n, str(n)) for n in service["monthly"]["nth"]]
        return "%s %s" % (" & ".join(nth), names[service["monthly"]["weekday"]])
    return ""


if __name__ == "__main__":
    main()
