import pytest

from app.services.pricing import calculate_dynamic_price, price_multiplier_for_occupancy


@pytest.mark.parametrize(
    ("occupancy", "expected"),
    [
        (0, 1.0),
        (39.99, 1.0),
        (40, 1.1),
        (69.99, 1.1),
        (70, 1.25),
        (90, 1.25),
        (90.01, 1.5),
        (100, 1.5),
    ],
)
def test_occupancy_tiers_include_exact_boundaries(occupancy: float, expected: float) -> None:
    assert price_multiplier_for_occupancy(occupancy) == expected


def test_dynamic_price_is_rounded_and_never_negative() -> None:
    assert calculate_dynamic_price(123.456, 40) == 135.8
    assert calculate_dynamic_price(-10, 100) == 0
