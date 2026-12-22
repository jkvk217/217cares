"""Sync the public Illinois Help Network Google Calendar into data/calendar.json.

Reads the calendar's public iCal feed (no API key, no Google login) and keeps
only *notice* events: events whose title starts with a tag such as [CLOSED],
[RECALL], [EVENT], [ALERT] or [NOTICE] (Spanish tags accepted too). Plain events
whose title is a pantry name are the weekly schedule mirror and are skipped.

    py -3 tools/sync_calendar.py

If the feed cannot be fetched, the previous data/calendar.json is left alone so
the site keeps the information it already had.
"""
import json
import os
import re
import sys
import urllib.request
from datetime import date, datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "calendar.json")
CAL_ID = "53100762bb0a31e1847ea2ac716fb70b6083f9d78d6bab3c0581b22850c1a228@group.calendar.google.com"
ICS_URL = "https://calendar.google.com/calendar/ical/%s/public/basic.ics" % CAL_ID.replace("@", "%40")
CAL_NAME = "Food Pantries | Springfield, IL"
WINDOW_DAYS = 90
MAX_OCCURRENCES = 60

TAGS = {
    "CLOSED": "closure", "CERRADO": "closure", "CERRADA": "closure",
    "RECALL": "recall", "RETIRO": "recall",
    "EVENT": "event", "EVENTO": "event",
    "ALERT": "alert", "ALERTA": "alert",
    "NOTICE": "notice", "AVISO": "notice",
}
TAG_RE = re.compile(r"^\s*\[([A-Za-z]+)\]\s*(.*)$", re.S)
URL_RE = re.compile(r"https?://[^\s<>\"')]+")


def norm(s):
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


# ---- Chicago wall clock (no tz database on plain Windows Python) ----------

def _nth_sunday(year, month, n):
    d = date(year, month, 1)
    d += timedelta(days=(6 - d.weekday()) % 7)
    return d + timedelta(days=7 * (n - 1))


def _dst_utc_range(year):
    start_local = datetime.combine(_nth_sunday(year, 3, 2), datetime.min.time()) + timedelta(hours=2)
    end_local = datetime.combine(_nth_sunday(year, 11, 1), datetime.min.time()) + timedelta(hours=2)
    return start_local - timedelta(hours=6), end_local - timedelta(hours=5)


def utc_to_central(y, mo, d, h, mi, s=0):
    u = datetime(y, mo, d, h, mi, s)
    start, end = _dst_utc_range(y)
    off = -5 if start <= u < end else -6
    c = u + timedelta(hours=off)
    return (c.year, c.month, c.day, c.hour, c.minute)


# ---- iCal parsing ---------------------------------------------------------

def unfold(text):
    out = []
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if raw[:1] in (" ", "\t") and out:
            out[-1] += raw[1:]
        else:
            out.append(raw)
    return out


def unescape(s):
    return (s.replace("\\N", "\n").replace("\\n", "\n")
             .replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\"))


def parse_line(line):
    if ":" not in line:
        return None, {}, ""
    head, value = line.split(":", 1)
    parts = head.split(";")
    name = parts[0].upper()
    params = {}
    for p in parts[1:]:
        if "=" in p:
            k, v = p.split("=", 1)
            params[k.upper()] = v.strip('"')
    return name, params, value


def parse_dt(value, params):
    """Return (y, m, d, hh, mm, all_day) in Chicago wall time."""
    v = value.strip()
    all_day = params.get("VALUE") == "DATE" or "T" not in v
    if all_day:
        return int(v[0:4]), int(v[4:6]), int(v[6:8]), 0, 0, True
    y, mo, d = int(v[0:4]), int(v[4:6]), int(v[6:8])
    h, mi, s = int(v[9:11]), int(v[11:13]), int(v[13:15]) if len(v) >= 15 else 0
    if v.endswith("Z"):
        y, mo, d, h, mi = utc_to_central(y, mo, d, h, mi, s)
    return y, mo, d, h, mi, False


def parse_events(text):
    events = []
    cur = None
    for line in unfold(text):
        if line == "BEGIN:VEVENT":
            cur = {"exdate": [], "props": {}}
            continue
        if line == "END:VEVENT":
            if cur is not None:
                events.append(cur)
            cur = None
            continue
        if cur is None:
            continue
        name, params, value = parse_line(line)
        if name == "EXDATE":
            for chunk in value.split(","):
                cur["exdate"].append(parse_dt(chunk, params)[:3])
        elif name in ("DTSTART", "DTEND"):
            cur["props"][name] = parse_dt(value, params)
        elif name == "RRULE":
            rule = {}
            for chunk in value.split(";"):
                if "=" in chunk:
                    k, v = chunk.split("=", 1)
                    rule[k.upper()] = v
            cur["props"][name] = rule
        elif name:
            cur["props"][name] = unescape(value)
    return events


# ---- recurrence -----------------------------------------------------------

def expand(start, rule, exdate, win_start, win_end):
    """Yield (y, m, d) occurrence dates of a DTSTART date inside the window."""
    y, mo, d = start[0], start[1], start[2]
    freq = (rule.get("FREQ") or "").upper()
    interval = max(1, int(rule.get("INTERVAL") or 1))
    until = None
    if rule.get("UNTIL"):
        u = rule["UNTIL"]
        until = (int(u[0:4]), int(u[4:6]), int(u[6:8]))
    count = int(rule["COUNT"]) if rule.get("COUNT") else None
    byday = []
    for token in (rule.get("BYDAY") or "").split(","):
        token = token.strip()
        if not token:
            continue
        m = re.match(r"^([+-]?\d+)?([A-Z]{2})$", token)
        if m:
            wd = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}[m.group(2)]
            byday.append((int(m.group(1)) if m.group(1) else None, wd))
    bymonthday = [int(x) for x in (rule.get("BYMONTHDAY") or "").split(",") if x.strip()]
    base_wd = date(y, mo, d).weekday()

    def ok(date_):
        if until and date_ > until:
            return False
        return exdate is None or (date_.year, date_.month, date_.day) not in exdate

    produced = 0
    limit = min(MAX_OCCURRENCES, count if count is not None else MAX_OCCURRENCES)
    if freq == "DAILY":
        cur = date(y, mo, d)
        while cur <= win_end and produced < limit:
            if not byday or cur.weekday() in [w for _n, w in byday]:
                if until and cur > until:
                    break
                if cur >= win_start and ok(cur):
                    yield (cur.year, cur.month, cur.day)
                produced += 1
            cur += timedelta(days=interval)
    elif freq == "WEEKLY":
        days = sorted({w for _n, w in byday}) if byday else [base_wd]
        week0 = date(y, mo, d) - timedelta(days=date(y, mo, d).weekday())
        while week0 <= win_end and produced < limit:
            for wd in days:
                if produced >= limit:
                    break
                cur = week0 + timedelta(days=wd)
                if cur < date(y, mo, d):
                    continue
                if until and cur > until:
                    break
                if cur >= win_start and ok(cur):
                    yield (cur.year, cur.month, cur.day)
                produced += 1
            week0 += timedelta(weeks=interval)
    elif freq == "MONTHLY":
        y0, m0 = y, mo
        while produced < limit:
            if date(y0, m0, 1) > win_end:
                break
            total = (date(y0 + (m0 == 12), m0 % 12 + 1, 1) - timedelta(days=1)).day
            candidates = []
            if bymonthday:
                candidates = [date(y0, m0, idx) for idx in bymonthday if 1 <= idx <= total]
            elif byday:
                for nth, wd in byday:
                    matches = [date(y0, m0, dd) for dd in range(1, total + 1)
                               if date(y0, m0, dd).weekday() == wd]
                    if not matches:
                        continue
                    if nth is None:
                        candidates.extend(matches)
                    elif nth > 0 and nth <= len(matches):
                        candidates.append(matches[nth - 1])
                    elif nth < 0 and -nth <= len(matches):
                        candidates.append(matches[nth])
            else:
                candidates = [date(y0, m0, d)]
            for cur in sorted(candidates):
                if cur < date(y, mo, d):
                    continue
                if until and cur > until:
                    break
                if cur >= win_start and ok(cur):
                    yield (cur.year, cur.month, cur.day)
                produced += 1
            m0 += interval
            y0 += (m0 - 1) // 12
            m0 = (m0 - 1) % 12 + 1
    else:
        cur = date(y, mo, d)
        if cur >= win_start and ok(cur):
            yield (cur.year, cur.month, cur.day)


# ---- main conversion ------------------------------------------------------

def load_pantries():
    try:
        with open(os.path.join(ROOT, "data", "pantries.json"), encoding="utf-8") as fh:
            return json.load(fh).get("pantries", [])
    except Exception:
        return []


def match_pantry(text, pantries):
    hay = norm(text)
    for p in pantries:
        name = norm(p.get("name"))
        if name and len(name) > 4 and name in hay:
            return p.get("id")
    return None


def iso_day(t):
    return "%04d-%02d-%02d" % (t[0], t[1], t[2])


def iso_stamp(t):
    return "%04d-%02d-%02dT%02d:%02d" % (t[0], t[1], t[2], t[3], t[4])


def build_notices(events, pantries, today, win_end):
    out = []
    for ev in events:
        props = ev["props"]
        if str(props.get("STATUS", "")).upper() == "CANCELLED":
            continue
        summary = props.get("SUMMARY", "") or ""
        if str(summary).strip().upper() == "CANCELLED":
            continue
        m = TAG_RE.match(summary)
        if not m:
            continue
        kind = TAGS.get(m.group(1).upper())
        if not kind:
            continue
        title = m.group(2).strip() or m.group(1).capitalize()
        start = props.get("DTSTART")
        if not start:
            continue
        end = props.get("DTEND")
        rule = props.get("RRULE")
        desc = (props.get("DESCRIPTION") or "").strip()
        loc = (props.get("LOCATION") or "").strip()
        url_m = URL_RE.search(desc)
        link = url_m.group(0).rstrip(".") if url_m else None
        exdate = set(ev.get("exdate") or [])
        uid = props.get("UID") or norm(title)

        if rule:
            occurrences = list(expand(start, rule, exdate, today, win_end))
        else:
            occurrences = [(start[0], start[1], start[2])] if (start[0], start[1], start[2]) >= (today.year, today.month, today.day) else []
        for occ in occurrences:
            occ_date = date(occ[0], occ[1], occ[2])
            if occ_date > win_end:
                continue
            all_day = start[5]
            item = {
                "id": "%s@%s" % (uid, iso_day(occ)),
                "kind": kind,
                "title": title,
                "pantry": match_pantry(title + " " + desc, pantries) if kind == "closure" else None,
                "location": loc,
                "allDay": all_day,
                "start": iso_day(occ) if all_day else iso_stamp((occ[0], occ[1], occ[2], start[3], start[4])),
                "end": None,
                "description": desc,
                "link": link,
            }
            if end:
                ed = date(end[0], end[1], end[2])
                if all_day and ed > occ_date:
                    last = ed - timedelta(days=1)
                    item["end"] = iso_day((last.year, last.month, last.day))
                elif not all_day and (ed > occ_date or (ed == occ_date and (end[3], end[4]) > (start[3], start[4]))):
                    item["end"] = iso_stamp((end[0], end[1], end[2], end[3], end[4]))
            # A notice is over when its last day is before today.
            last_day = (item["end"] or item["start"])[:10]
            if last_day < iso_day((today.year, today.month, today.day)):
                continue
            out.append(item)
    out.sort(key=lambda n: (n["start"], n["title"]))
    return out


def main():
    today = datetime.utcnow().date()
    win_end = today + timedelta(days=WINDOW_DAYS)
    try:
        req = urllib.request.Request(ICS_URL, headers={"User-Agent": "217cares-sync/1.0"})
        with urllib.request.urlopen(req, timeout=25) as res:
            text = res.read().decode("utf-8", "replace")
        events = parse_events(text)
        notices = build_notices(events, load_pantries(), today, win_end)
    except Exception as exc:  # network, HTTP or parse failure: keep the old file
        print("calendar sync failed (%s) - keeping existing data/calendar.json" % exc)
        if not os.path.exists(OUT):
            with open(OUT, "w", encoding="utf-8") as fh:
                json.dump({"syncedAt": None, "calendar": CAL_NAME, "notices": []}, fh, ensure_ascii=False, indent=2)
        return 1
    payload = {
        "syncedAt": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "calendar": CAL_NAME,
        "notices": notices,
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    print("calendar sync ok: %d notice(s) -> data/calendar.json" % len(notices))
    return 0


if __name__ == "__main__":
    sys.exit(main())
