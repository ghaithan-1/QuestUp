"""Calculate QuestUp ranks and XP progression."""

RANK_THRESHOLDS = (
    ("Beginner", 0),
    ("Apprentice", 100),
    ("Achiever", 600),
    ("Expert", 1000),
    ("Master", 1750),
    ("Legend", 3000),
)


def calculate_rank(total_xp: int) -> dict:
    """Return rank and progression details for a user's lifetime XP."""

    if not isinstance(total_xp, int) or isinstance(total_xp, bool):
        raise ValueError("Total XP must be an integer.")

    if total_xp < 0:
        raise ValueError("Total XP cannot be negative.")

    current_index = 0

    for index, (_, threshold) in enumerate(RANK_THRESHOLDS):
        if total_xp >= threshold:
            current_index = index
        else:
            break

    current_rank, current_threshold = RANK_THRESHOLDS[current_index]

    # The user has reached the maximum rank.
    if current_index == len(RANK_THRESHOLDS) - 1:
        return {
            "rank": current_rank,
            "total_xp": total_xp,
            "current_rank_xp": current_threshold,
            "next_rank": None,
            "next_rank_xp": None,
            "xp_remaining": 0,
            "progress_percent": 100.0,
            "is_max_rank": True,
        }

    next_rank, next_threshold = RANK_THRESHOLDS[current_index + 1]

    xp_into_rank = total_xp - current_threshold
    xp_required_for_rank = next_threshold - current_threshold

    progress_percent = round(
        (xp_into_rank / xp_required_for_rank) * 100,
        1,
    )

    return {
        "rank": current_rank,
        "total_xp": total_xp,
        "current_rank_xp": current_threshold,
        "next_rank": next_rank,
        "next_rank_xp": next_threshold,
        "xp_remaining": next_threshold - total_xp,
        "progress_percent": progress_percent,
        "is_max_rank": False,
    }
