MINUTES = 15

REQUIRED_PERMISSIONS = (
    "Truck::Get Engine On",
    "Truck::Get Location History",
)


def _is_valid_location(location):
    return (
        isinstance(location, dict)
        and location.get("latitude") is not None
        and location.get("longitude") is not None
    )


def handle(user, parameters, ditto, has_permission) -> list[dict]:
    for permission in REQUIRED_PERMISSIONS:
        if not has_permission(user, permission):
            raise PermissionError(f"Missing permission: {permission}")

    results = []
    for thing in ditto.things("Truck"):
        thing_id = thing["thingId"]
        attributes = thing.get("attributes") or {}

        engine_on = attributes.get("engine_on")
        if engine_on is not True:
            continue

        history = list(ditto.history(thing_id, "location", MINUTES) or [])

        # Without a value for every minute, the need cannot be verified
        if len(history) < MINUTES:
            continue
        if not all(_is_valid_location(location) for location in history):
            continue

        first = history[0]
        if any(
            location["latitude"] != first["latitude"]
            or location["longitude"] != first["longitude"]
            for location in history
        ):
            continue

        results.append(
            {
                "thing_id": thing_id,
                "engine_on": engine_on,
                "location_history": history,
            }
        )

    return results
