import csv
from datetime import date
from pathlib import Path


APP_DIR = Path(__file__).resolve().parent
CALENDAR_FILE = APP_DIR.parent / "generator" / "calendar" / "calendar_events.csv"
PREVIEW_FILE = APP_DIR / "calendar_events_preview.csv"


def load_calendar(path: Path) -> dict:
    required = {"start_date", "end_date", "kind", "name", "source"}
    events = []
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if not required.issubset(reader.fieldnames or ()):
            raise ValueError("Calendar CSV is missing required columns.")
        for row in reader:
            event = {key: (row[key] or "").strip() for key in required}
            try:
                start = date.fromisoformat(event["start_date"])
                end = date.fromisoformat(event["end_date"])
            except ValueError as error:
                raise ValueError(f"Invalid date on calendar CSV row {reader.line_num}.") from error
            if end < start or not event["name"] or not event["kind"]:
                raise ValueError(f"Invalid event on calendar CSV row {reader.line_num}.")
            event.update(start_date=start.isoformat(), end_date=end.isoformat())
            events.append(event)
    return {
        "source": "generator/calendar/calendar_events.csv",
        "events": sorted(events, key=lambda event: (event["start_date"], event["name"])),
    }


def dashboard_calendar() -> dict:
    use_snapshot = not CALENDAR_FILE.is_file()
    try:
        data = load_calendar(PREVIEW_FILE if use_snapshot else CALENDAR_FILE)
    except (OSError, ValueError) as error:
        return {"error": f"Could not load calendar events: {error}"}
    data["snapshot"] = use_snapshot
    return data
