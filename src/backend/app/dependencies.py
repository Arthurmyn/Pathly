from datetime import date


def get_today() -> date:
    """The date status rules use (a queue, a catalogue page). A dependency, so tests set the day."""
    return date.today()
