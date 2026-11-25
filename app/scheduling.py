from calendar import monthrange
from datetime import date

WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def parse_date(value, error):
    try:
        parsed_date = date.fromisoformat(value)
        if parsed_date.isoformat() != value:
            raise ValueError
    except ValueError:
        raise ValueError(error) from None
    return parsed_date


def is_recurring_today(task, today):
    if task.recurrence == "daily":
        return True
    if task.recurrence == "weekly" and task.recurrence_days:
        return WEEKDAYS[today.weekday()] in task.recurrence_days.split(",")
    if task.recurrence_start is None or today < task.recurrence_start:
        return False
    if task.recurrence == "weekly":
        return today.weekday() == task.recurrence_start.weekday()
    if task.recurrence == "monthly":
        last_day = monthrange(today.year, today.month)[1]
        return today.day == min(task.recurrence_start.day, last_day)
    return False
