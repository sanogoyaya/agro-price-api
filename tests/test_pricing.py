import pytest

from app.pricing import average_price, final_price, price_per_kg


def test_average_price():
    assert average_price([350, 300, 250]) == 300


def test_average_price_empty_list():
    with pytest.raises(ValueError):
        average_price([])


def test_price_per_kg():
    assert price_per_kg(25000, 50) == 500


def test_price_per_kg_zero_weight():
    with pytest.raises(ValueError):
        price_per_kg(25000, 0)


def test_final_price_simple():
    assert final_price(300, 10) == 3000


def test_final_price_with_transport_and_margin():
    # (300 x 10 + 500) x 1.10 = 3850
    assert final_price(300, 10, transport_cost=500, margin_percent=10) == 3850


@pytest.mark.parametrize("args", [(300, 0), (300, -5), (-1, 10), (300, 10, -100)])
def test_final_price_rejects_bad_values(args):
    with pytest.raises(ValueError):
        final_price(*args)


@pytest.mark.parametrize(
    "args",
    [(300, float("inf")), (300, float("nan")), (300, 10, float("inf")), (1e300, 1e300)],
)
def test_final_price_rejects_non_finite(args):
    with pytest.raises(ValueError):
        final_price(*args)
