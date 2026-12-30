PERMISSION = "Container::Get Destination Port"
EXCLUDED_PORTS = {"valencia", "porto"}


def handle(user, parameters, ditto, has_permission) -> list[dict]:
    if not has_permission(user, PERMISSION):
        raise PermissionError(f"Missing permission: {PERMISSION}")

    results = []
    for thing in ditto.things("Container"):
        attributes = thing.get("attributes") or {}
        destination_port = attributes.get("destination_port")
        if destination_port is None:
            continue
        if destination_port.strip().casefold() in EXCLUDED_PORTS:
            continue
        results.append(
            {
                "thing_id": thing["thingId"],
                "destination_port": destination_port,
            }
        )
    return results
