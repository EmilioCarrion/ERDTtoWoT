from shapely.geometry import Point, Polygon

THING_TYPE = "Container"
REQUIRED_PERMISSIONS = (
    "Container::Get Location",
    "Container::Get Humidity",
)
MIN_HUMIDITY = 75


def handle(user, parameters, ditto, has_permission) -> list[dict]:
    for permission in REQUIRED_PERMISSIONS:
        if not has_permission(user, permission):
            raise PermissionError(f"Missing permission: {permission}")

    zone = Polygon(
        [(c["longitude"], c["latitude"]) for c in parameters["zone"]]
    )

    results = []
    for thing in ditto.things(THING_TYPE):
        attributes = thing.get("attributes") or {}
        humidity = attributes.get("humidity")
        location = attributes.get("location")

        if humidity is None or not location:
            continue
        latitude = location.get("latitude")
        longitude = location.get("longitude")
        if latitude is None or longitude is None:
            continue

        if humidity < MIN_HUMIDITY:
            continue
        # Points on the boundary are considered part of the zone
        if zone.covers(Point(longitude, latitude)):
            continue

        results.append(
            {
                "thing_id": thing["thingId"],
                "location": location,
                "humidity": humidity,
            }
        )

    return results
