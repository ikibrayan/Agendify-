"""Cálculo de días sin apostar y dinero ahorrado."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.models import UserHabit
from app.services.progress import calculate_progress, days_since, money_saved

START = datetime(2026, 3, 1, 22, 0, tzinfo=UTC)


def habit(baseline: str | None = "70000", currency: str = "COP") -> UserHabit:
    return UserHabit(
        streak_started_at=START,
        baseline_weekly_spend=Decimal(baseline) if baseline is not None else None,
        currency=currency,
    )


@pytest.mark.parametrize(
    ("elapsed", "expected_days"),
    [
        (timedelta(0), 0),
        (timedelta(hours=2), 0),  # pasar la medianoche no cuenta como un día
        (timedelta(hours=23, minutes=59), 0),
        (timedelta(days=1), 1),
        (timedelta(days=10, hours=5), 10),
        (timedelta(days=365), 365),
    ],
)
def test_days_without(elapsed: timedelta, expected_days: int) -> None:
    assert days_since(START, START + elapsed) == expected_days


def test_streak_in_the_future_counts_as_zero() -> None:
    assert days_since(START, START - timedelta(hours=1)) == 0


def test_naive_datetimes_are_rejected() -> None:
    with pytest.raises(ValueError):
        days_since(START.replace(tzinfo=None), START)


def test_money_saved_is_daily_baseline_times_days() -> None:
    progress = calculate_progress(
        habit("70000"), now=START + timedelta(days=3, hours=1)
    )
    assert progress.days_without == 3
    assert progress.money_saved == Decimal("30000.00")
    assert progress.currency == "COP"
    assert progress.streak_started_at == START


def test_money_saved_is_rounded_to_cents() -> None:
    # 100000 / 7 = 14285.714...
    assert money_saved(Decimal("100000"), 1) == Decimal("14285.71")
    assert money_saved(Decimal("100000"), 2) == Decimal("28571.43")


def test_money_saved_is_zero_on_first_day() -> None:
    assert calculate_progress(habit(), now=START).money_saved == Decimal("0.00")


def test_money_saved_without_baseline_is_none() -> None:
    progress = calculate_progress(habit(baseline=None), now=START + timedelta(days=5))
    assert progress.days_without == 5
    assert progress.money_saved is None


def test_progress_uses_habit_currency() -> None:
    progress = calculate_progress(
        habit("70", currency="USD"), now=START + timedelta(days=7)
    )
    assert progress.money_saved == Decimal("70.00")
    assert progress.currency == "USD"
