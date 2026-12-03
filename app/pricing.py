"""Price calculation logic. Pure functions: easy to unit test."""


def average_price(prices):
    """Average of a list of prices, rounded to the nearest FCFA."""
    if not prices:
        raise ValueError("prices list is empty")
    return round(sum(prices) / len(prices))


def price_per_kg(bag_price, bag_weight_kg):
    """Convert the price of a bag into a price per kg."""
    if bag_weight_kg <= 0:
        raise ValueError("bag weight must be positive")
    if bag_price < 0:
        raise ValueError("price cannot be negative")
    return round(bag_price / bag_weight_kg)


def final_price(unit_price, quantity_kg, transport_cost=0, margin_percent=0):
    """Total cost = (unit price x quantity + transport) + margin %."""
    if quantity_kg <= 0:
        raise ValueError("quantity must be positive")
    if unit_price < 0 or transport_cost < 0 or margin_percent < 0:
        raise ValueError("values cannot be negative")
    subtotal = unit_price * quantity_kg + transport_cost
    return round(subtotal * (1 + margin_percent / 100))
