DIFFICULTY_POINTS = {
    "low": 10,
    "medium": 20,
    "high": 30,
}

PRIORITY_BONUS = {
    "low": 0,
    "medium": 5,
    "high": 10,
}


def calculate_task_points(difficulty, priority):
    """Return the XP awarded for completing a task."""

    if difficulty not in DIFFICULTY_POINTS:
        raise ValueError("Invalid task difficulty.")

    if priority not in PRIORITY_BONUS:
        raise ValueError("Invalid task priority.")

    return DIFFICULTY_POINTS[difficulty] + PRIORITY_BONUS[priority]
