from common import distance

MAX_DISTANCE_M = 2000


def handle(twin, parameters) -> list[dict]:
    """Trucks that are moving (speed above 0) at most 2 km away from the given place."""
    place = parameters["place"]
    result = []
    for truck in twin.read("Truck", "get_speed", "get_location"):
        if truck["speed"] <= 0:
            continue
        metres = distance(truck["location"], place)
        if metres <= MAX_DISTANCE_M:
            result.append({
                "thing_id": truck["thing_id"],
                "speed": truck["speed"],
                "location": truck["location"],
                "distance_m": metres,
            })
    return result
