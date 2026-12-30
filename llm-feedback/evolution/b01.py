REQUIRED_PERMISSIONS = (
    "Container::Get Door Open",
    "Container::Get Temperature",
)


def handle(user, parameters, ditto, has_permission) -> list[dict]:
    for permission in REQUIRED_PERMISSIONS:
        if not has_permission(user, permission):
            raise PermissionError(f"Missing permission: {permission}")

    temperature_limit = parameters["temperature_limit"]

    results = []
    for thing in ditto.things("Container"):
        attributes = thing.get("attributes") or {}
        door_open = attributes.get("door_open")
        temperature = attributes.get("temperature")

        if door_open is None or temperature is None:
            continue

        if door_open is True and temperature > temperature_limit:
            results.append(
                {
                    "thing_id": thing["thingId"],
                    "door_open": door_open,
                    "temperature": temperature,
                }
            )

    return results
