from shapely.geometry import Point, Polygon


def _to_polygon(coordinates):
    return Polygon([(c["longitude"], c["latitude"]) for c in coordinates])


def handle(user, parameters, ditto, has_permission) -> list[dict]:
    if not has_permission(user, "Truck::Get Location"):
        raise PermissionError("Missing permission: Truck::Get Location")

    zones = [
        _to_polygon(parameters["zone"]),
        _to_polygon(parameters["other_zone"]),
    ]

    results = []
    for thing in ditto.things("Truck"):
        location = (thing.get("attributes") or {}).get("location")
        if not location:
            continue

        latitude = location.get("latitude")
        longitude = location.get("longitude")
        if latitude is None or longitude is None:
            continue

        point = Point(longitude, latitude)
        if any(zone.covers(point) for zone in zones):
            results.append({"thing_id": thing["thingId"], "location": location})

    return results
