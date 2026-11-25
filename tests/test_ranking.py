import pytest

from app.services.ranking import calculate_rank


@pytest.mark.parametrize(
    ("xp", "expected_rank"),
    [
        (0, "Beginner"),
        (50, "Beginner"),
        (99, "Beginner"),
        (100, "Apprentice"),
        (599, "Apprentice"),
        (600, "Achiever"),
        (999, "Achiever"),
        (1000, "Expert"),
        (1749, "Expert"),
        (1750, "Master"),
        (2999, "Master"),
        (3000, "Legend"),
        (5000, "Legend"),
    ],
)
def test_rank_thresholds(xp, expected_rank):
    result = calculate_rank(xp)

    assert result["rank"] == expected_rank


def test_beginner_progress():
    result = calculate_rank(50)

    assert result["next_rank"] == "Apprentice"
    assert result["xp_remaining"] == 50
    assert result["progress_percent"] == 50.0


def test_achiever_progress():
    result = calculate_rank(750)

    assert result["rank"] == "Achiever"
    assert result["next_rank"] == "Expert"
    assert result["xp_remaining"] == 250
    assert result["progress_percent"] == 37.5


def test_exact_rank_threshold():
    result = calculate_rank(600)

    assert result["rank"] == "Achiever"
    assert result["progress_percent"] == 0.0


def test_legend_max_rank():
    result = calculate_rank(3500)

    assert result["rank"] == "Legend"
    assert result["next_rank"] is None
    assert result["xp_remaining"] == 0
    assert result["progress_percent"] == 100.0
    assert result["is_max_rank"] is True


@pytest.mark.parametrize("invalid_xp", [-1, -100, 4.5, "100", None, True])
def test_invalid_xp_rejected(invalid_xp):
    with pytest.raises(ValueError):
        calculate_rank(invalid_xp)
