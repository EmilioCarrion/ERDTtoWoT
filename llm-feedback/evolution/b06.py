from math import asin, cos, radians, sin, sqrt

EARTH_RADIUS_M = 6371008.8
MAX_DISTANCE_M = 3000

REQUIRED_PERMISSIONS = (
    "Container::Get Location",
    "Container::Get Temperature",
)


def _distance_m(a, b):
    """Great-circle (haversine) distance in metres between two coordinates."""
    lat1, lon1 = radians(a["latitude"]), radians(a["longitude"])
    lat2, lon2 = radians(b["latitude"]), radians(b["longitude"])
    h = (
        sin((lat2 - lat1) / 2) ** 2
        + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * asin(sqrt(min(1.0, h)))


def handle(user, parameters, ditto, has_permission) -> list[dict]:
    for permission in REQUIRED_PERMISSIONS:
        if not has_permission(user, permission):
            raise PermissionError(f"Missing permission: {permission}")

    place = parameters["place"]
    minimum = parameters["minimum"]
    maximum = parameters["maximum"]

    results = []
    for thing in ditto.things("Container"):
        attributes = thing.get("attributes") or {}
        location = attributes.get("location")
        temperature = attributes.get("temperature")

        if temperature is None or not location:
            continue
        if location.get("latitude") is None or location.get("longitude") is None:
            continue

        if not minimum <= temperature <= maximum:
            continue
        if _distance_m(place, location) > MAX_DISTANCE_M:
            continue

        results.append(
            {
                "thing_id": thing["thingId"],
                "location": location,
                "temperature": temperature,
            }
        )
    return results
