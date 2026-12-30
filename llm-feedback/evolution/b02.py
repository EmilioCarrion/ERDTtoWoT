PERMISSIONS = (
    "Container::Get Destination Port",
    "Container::Get Weight",
    "Container::Get Seal Id",
)


def handle(user, parameters, ditto, has_permission) -> list[dict]:
    for permission in PERMISSIONS:
        if not has_permission(user, permission):
            raise PermissionError(f"Missing permission: {permission}")

    port = parameters["port"]
    minimum_weight = parameters["minimum_weight"]
    text = parameters["text"]

    result = []
    for thing in ditto.things("Container"):
        attributes = thing.get("attributes") or {}
        destination_port = attributes.get("destination_port")
        weight = attributes.get("weight")
        seal_id = attributes.get("seal_id")

        if destination_port is None or weight is None or seal_id is None:
            continue

        if destination_port == port and weight >= minimum_weight and text in seal_id:
            result.append({
                "thing_id": thing["thingId"],
                "destination_port": destination_port,
                "weight": weight,
                "seal_id": seal_id,
            })

    return result
