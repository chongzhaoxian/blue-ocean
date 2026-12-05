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


def dashboard_calendar(export_file: Path | None = None) -> dict:
    source = export_file if export_file is not None and export_file.is_file() else CALENDAR_FILE
    use_snapshot = not source.is_file()
    try:
        data = load_calendar(PREVIEW_FILE if use_snapshot else source)
    except (OSError, ValueError) as error:
        return {"error": f"Could not load calendar events: {error}"}
    if source != CALENDAR_FILE:
        data["source"] = source.name
    assumptions = export_file.with_name("asm_calendar_daily.csv") if export_file is not None else None
    if assumptions is not None and assumptions.is_file():
        try:
            with assumptions.open(encoding="utf-8-sig", newline="") as file:
                for row in csv.DictReader(file):
                    day = date.fromisoformat(row["date"]).isoformat()
                    names = []
                    if row["payday"].lower() == "true":
                        names.append("Payday (assumed)")
                    if row["mega_sale"]:
                        names.append(f"Mega-sale {row['mega_sale']} (assumed)")
                    data["events"].extend({
                        "start_date": day, "end_date": day, "kind": "assumption",
                        "name": name, "source": assumptions.name,
                    } for name in names)
        except (OSError, ValueError, KeyError) as error:
            return {"error": f"Could not load calendar assumptions: {error}"}
        data["events"].sort(key=lambda event: (event["start_date"], event["name"]))
    data["snapshot"] = use_snapshot
    return data
