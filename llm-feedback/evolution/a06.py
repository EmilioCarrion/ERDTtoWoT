from shapely.geometry import Point, Polygon

REQUIRED_PERMISSIONS = ("Truck::Get Location", "Truck::Get Speed")


def handle(user, parameters, ditto, has_permission) -> list[dict]:
    for permission in REQUIRED_PERMISSIONS:
        if not has_permission(user, permission):
            raise PermissionError(f"Missing permission: {permission}")

    zone = Polygon(
        [(point["longitude"], point["latitude"]) for point in parameters["zone"]]
    )
    limit = parameters["limit"]

    results = []
    for thing in ditto.things("Truck"):
        attributes = thing.get("attributes") or {}
        speed = attributes.get("speed")
        location = attributes.get("location")
        if speed is None or not location:
            continue

        latitude = location.get("latitude")
        longitude = location.get("longitude")
        if latitude is None or longitude is None:
            continue

        # covers() also includes trucks located exactly on the zone's border
        if speed > limit and zone.covers(Point(longitude, latitude)):
            results.append(
                {
                    "thing_id": thing["thingId"],
                    "location": location,
                    "speed": speed,
                }
            )

    return results
