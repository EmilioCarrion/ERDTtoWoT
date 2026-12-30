MODEL = "Container"
WINDOW_MINUTES = 10

REQUIRED_PERMISSIONS = (
    f"{MODEL}::Get Door Open",
    f"{MODEL}::Get Temperature History",
)


def handle(user, parameters, ditto, has_permission) -> list[dict]:
    """Containers with the door closed and more than one distinct temperature
    in the last 10 minutes."""
    for permission in REQUIRED_PERMISSIONS:
        if not has_permission(user, permission):
            raise PermissionError(f"Missing permission: {permission}")

    results = []
    for thing in ditto.things(MODEL):
        thing_id = thing["thingId"]
        door_open = (thing.get("attributes") or {}).get("door_open")

        # A missing value (None) is not the same as a closed door
        if door_open is not False:
            continue

        history = ditto.history(thing_id, "temperature", WINDOW_MINUTES) or []
        temperatures = [value for value in history if value is not None]

        # The history has one sample per minute, so distinct values are counted
        if len(set(temperatures)) <= 1:
            continue

        results.append(
            {
                "thing_id": thing_id,
                "door_open": door_open,
                "temperature_history": temperatures,
            }
        )

    return results
