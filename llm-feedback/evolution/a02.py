from math import asin, cos, radians, sin, sqrt

EARTH_RADIUS_M = 6371008.8
MAX_DISTANCE_M = 2000
REQUIRED_PERMISSIONS = ("Truck::Get Speed", "Truck::Get Location")


def _distance_m(a, b):
    """Great-circle (haversine) distance in metres between two coordinates."""
    lat1, lon1 = radians(a["latitude"]), radians(a["longitude"])
    lat2, lon2 = radians(b["latitude"]), radians(b["longitude"])
    h = (
        sin((lat2 - lat1) / 2) ** 2
        + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * asin(sqrt(min(1.0, h)))


def _has_coordinates(location):
    return (
        isinstance(location, dict)
        and location.get("latitude") is not None
        and location.get("longitude") is not None
    )


def handle(user, parameters, ditto, has_permission) -> list[dict]:
    for permission in REQUIRED_PERMISSIONS:
        if not has_permission(user, permission):
            raise PermissionError(f"Missing permission: {permission}")

    place = parameters["place"]

    result = []
    for thing in ditto.things("Truck"):
        attributes = thing.get("attributes") or {}
        speed = attributes.get("speed")
        location = attributes.get("location")

        if speed is None or not _has_coordinates(location):
            continue

        if speed > 0 and _distance_m(place, location) <= MAX_DISTANCE_M:
            result.append(
                {
                    "thing_id": thing["thingId"],
                    "speed": speed,
                    "location": location,
                }
            )
    return result
