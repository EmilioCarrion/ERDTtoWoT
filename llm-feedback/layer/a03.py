from common import inside


def handle(twin, parameters) -> list[dict]:
    """Return the trucks whose current location is inside at least one of the two zones."""
    zones = (parameters["zone"], parameters["other_zone"])
    return [
        {"thing_id": truck["thing_id"], "location": truck["location"]}
        for truck in twin.read("Truck", "get_location")
        if any(inside(truck["location"], zone) for zone in zones)
    ]
