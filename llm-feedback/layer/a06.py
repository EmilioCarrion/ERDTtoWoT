from common import inside


def handle(twin, parameters) -> list[dict]:
    """Return the trucks inside the zone that drive faster than the limit (km/h), with their location and speed."""
    zone, limit = parameters["zone"], parameters["limit"]
    return [
        truck
        for truck in twin.read("Truck", "Get Location", "Get Speed")
        if truck["speed"] > limit and inside(truck["location"], zone)
    ]
