"""Trucks with the engine on that have been at exactly the same position for the last 15 minutes."""

MINUTES = 15


def _coordinates(location):
    """Latitude and longitude of a location, or None if it is missing or incomplete."""
    if not location:
        return None
    latitude, longitude = location.get("latitude"), location.get("longitude")
    if latitude is None or longitude is None:
        return None
    return latitude, longitude


def _stationary(history):
    """Whether the history covers the whole period with a single, known position."""
    if len(history) < MINUTES:
        return False
    positions = {_coordinates(location) for location in history}
    return len(positions) == 1 and None not in positions


def handle(twin, parameters) -> list[dict]:
    trucks = twin.read("Truck", "Get Engine On", "Get Location History", minutes=MINUTES)
    return [
        {
            "thing_id": truck["thing_id"],
            "engine_on": truck["engine_on"],
            "location": truck["location_history"][-1],
        }
        for truck in trucks
        if truck["engine_on"] is True and _stationary(truck["location_history"])
    ]
