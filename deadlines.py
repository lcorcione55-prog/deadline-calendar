#!/usr/bin/env python3
"""Turn a plain text list of deadlines into a calendar file with reminders.

Line format:  YYYY-MM-DD | Title | days before to remind | yearly
The last two parts are optional.
"""
import argparse
import hashlib
import sys
from datetime import date, datetime, timedelta, timezone


def parse(text):
    events = []
    for number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("|")]
        try:
            day = date.fromisoformat(parts[0])
            title = parts[1]
            remind = parts[2] if len(parts) > 2 and parts[2] else "7,1"
            days = [int(d) for d in remind.split(",")]
            repeat = parts[3].lower() if len(parts) > 3 else ""
            if not title or repeat not in ("", "yearly") or any(d < 0 for d in days):
                raise ValueError
        except (ValueError, IndexError):
            raise ValueError(f"line {number} is not valid: {line}")
        events.append((day, title, days, repeat == "yearly"))
    return events


def escape(text):
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")


def fold(line):
    """Calendar files limit lines to 75 bytes."""
    out, current = [], ""
    for char in line:
        if len((current + char).encode()) > 75:
            out.append(current)
            current = " "
        current += char
    return out + [current]


def to_ics(events, now=None):
    stamp = (now or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//deadline-calendar//EN"]
    for day, title, days, yearly in events:
        uid = hashlib.sha1(f"{day}{title}".encode()).hexdigest()
        lines += ["BEGIN:VEVENT", f"UID:{uid}@deadline-calendar", f"DTSTAMP:{stamp}",
                  f"DTSTART;VALUE=DATE:{day:%Y%m%d}",
                  f"DTEND;VALUE=DATE:{day + timedelta(days=1):%Y%m%d}",
                  f"SUMMARY:{escape(title)}"]
        if yearly:
            lines.append("RRULE:FREQ=YEARLY")
        for before in days:
            # 09:00 local, N days before (all-day events start at midnight).
            trigger = f"-P{before - 1}DT15H" if before else "PT9H"
            lines += ["BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{escape(title)}",
                      f"TRIGGER:{trigger}", "END:VALARM"]
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "".join(part + "\r\n" for line in lines for part in fold(line))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input")
    parser.add_argument("-o", "--output", default="deadlines.ics")
    args = parser.parse_args()
    with open(args.input, encoding="utf-8-sig") as f:
        try:
            events = parse(f.read())
        except ValueError as e:
            sys.exit(str(e))
    with open(args.output, "w", encoding="utf-8", newline="") as f:
        f.write(to_ics(events))
    print(f"Wrote {len(events)} events to {args.output}. Open it to import into your calendar.")


if __name__ == "__main__":
    main()
